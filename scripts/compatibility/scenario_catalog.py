"""Host proof for in-memory scenario discovery and virtual asset resolution."""

import re
from dataclasses import dataclass

_COMPONENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_. -]*")
_DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])", re.IGNORECASE)


@dataclass(frozen=True)
class Limits:
    manifest_bytes: int = 1024 * 1024
    entries: int = 4096
    roots: int = 16
    path_bytes: int = 240
    path_depth: int = 16
    link_hops: int = 16
    work: int = 100_000


@dataclass(frozen=True)
class Entry:
    path: str
    kind: str = "file"
    target: str | None = None
    profile: str | None = None


@dataclass(frozen=True)
class Candidate:
    path: str
    asset_directory: str | None
    profile_status: str


class CatalogError(ValueError):
    def __init__(self, code, path=None):
        self.code = code
        self.path = path
        super().__init__(code if path is None else f"{code}: {path}")


class _Budget:
    def __init__(self, units, error):
        self.remaining = units
        self.error = error

    def charge(self, units=1):
        if units > self.remaining:
            raise CatalogError(self.error)
        self.remaining -= units


def _parts(path, limits):
    if type(path) is not str:
        raise CatalogError("unsafe_path")
    if len(path) > limits.path_bytes:
        raise CatalogError("path_length")
    if path.count("/") >= limits.path_depth:
        raise CatalogError("path_depth")
    parts = tuple(path.split("/"))
    for part in parts:
        if (not _COMPONENT.fullmatch(part) or part.endswith((" ", "."))
                or _DEVICE.fullmatch(part.split(".", 1)[0].rstrip(" "))):
            raise CatalogError("unsafe_path")
    return parts


def _key(parts):
    return tuple(part.lower() for part in parts)


def _within(path, root):
    return len(path) > len(root) and path[:len(root)] == root


class ScenarioCatalog:
    def __init__(self, roots: tuple[str, ...], entries: tuple[Entry, ...],
                 limits: Limits = Limits()):
        # The proof accepts bounded in-memory sequences, never a path to a manifest.
        if type(roots) is not tuple or type(entries) is not tuple:
            raise CatalogError("invalid_manifest")
        if not 0 < len(roots) <= limits.roots:
            raise CatalogError("root_limit")
        if len(entries) > limits.entries:
            raise CatalogError("entry_limit")

        self._limits = limits
        self._roots = []
        self._nodes = {}
        self._scenarios = []
        work = _Budget(limits.work, "work_limit")
        size = _Budget(limits.manifest_bytes, "manifest_limit")

        # Include a fixed unit of metadata per root/entry and all textual fields.
        root_spellings = {}
        for root in roots:
            parts = _parts(root, limits)
            size.charge(1 + len(root))
            key = _key(parts)
            for previous in self._roots:
                work.charge()
                if key == previous or _within(key, previous) or _within(previous, key):
                    raise CatalogError("overlapping_roots", root)
            for depth in range(1, len(parts) + 1):
                work.charge()
                prefix = parts[:depth]
                if root_spellings.setdefault(key[:depth], prefix) != prefix:
                    raise CatalogError("case_conflict", "/".join(prefix))
            self._roots.append(key)
            self._nodes[key] = Entry(root, "dir")

        explicit = set()
        for entry in entries:
            if type(entry) is not Entry:
                raise CatalogError("invalid_entry")
            parts = _parts(entry.path, limits)
            self._validate_entry(entry, size)
            key = _key(parts)
            for rank, root in enumerate(self._roots):
                work.charge()
                if _within(key, root):
                    break
            else:
                raise CatalogError("outside_roots", entry.path)

            for depth in range(len(root), len(parts) + 1):
                work.charge()
                prefix = key[:depth]
                spelling = "/".join(parts[:depth])
                prior = self._nodes.get(prefix)
                if prior is not None and prior.path != spelling:
                    raise CatalogError("case_conflict", spelling)
                if depth < len(parts):
                    if prior is None:
                        self._nodes[prefix] = Entry(spelling, "dir")
                    elif prior.kind != "dir":
                        raise CatalogError("non_directory_parent", spelling)
                elif key in explicit:
                    raise CatalogError("ambiguous_entry", spelling)
                elif prior is not None and entry.kind != "dir":
                    raise CatalogError("non_directory_parent", spelling)
            explicit.add(key)
            self._nodes[key] = entry
            if entry.kind == "file" and key[-1].endswith(".biq"):
                self._scenarios.append((rank, key))

    def _validate_entry(self, entry, size):
        if type(entry.kind) is not str or entry.kind not in ("file", "dir", "link"):
            raise CatalogError("invalid_entry", entry.path)
        length = 1 + len(entry.path) + len(entry.kind)
        if entry.kind == "link":
            if type(entry.target) is not str:
                raise CatalogError("invalid_link", entry.path)
            if len(entry.target) > self._limits.path_bytes:
                raise CatalogError("path_length", entry.path)
            # Account for a conservative UTF-8 ceiling before inspecting a target.
            length += len(entry.target) if entry.target.isascii() else 4 * len(entry.target)
        elif entry.target is not None:
            raise CatalogError("invalid_entry", entry.path)
        if entry.profile is not None:
            if (entry.kind != "file" or type(entry.profile) is not str
                    or len(entry.profile) > 24 or not entry.profile.isascii()
                    or not entry.profile.isprintable()):
                raise CatalogError("invalid_profile", entry.path)
            length += len(entry.profile)
        size.charge(length)

    def candidates(self) -> tuple[Candidate, ...]:
        """List regular .biq manifest entries by root order and folded path."""
        work = _Budget(self._limits.work, "work_limit")
        found = []
        work.charge(len(self._scenarios))
        for _, key in sorted(self._scenarios):
            entry = self._nodes[key]
            neighbor = self._nodes.get(key[:-1] + (key[-1][:-4],))
            asset_dir = neighbor.path if neighbor and neighbor.kind == "dir" else None
            status = ("candidate_rules_profile" if entry.profile == "BICX 12.8"
                      else "unsupported_profile")
            found.append(Candidate(entry.path, asset_dir, status))
        return tuple(found)

    def resolve(self, reference: str) -> str:
        """Return the canonical virtual file path, or raise a stable diagnostic."""
        relative = _key(_parts(reference, self._limits))
        work = _Budget(self._limits.work, "work_limit")
        for root in self._roots:
            work.charge()
            if sum(map(len, root)) + len(root) + len(reference) > self._limits.path_bytes:
                raise CatalogError("path_length")
            if len(root) + len(relative) > self._limits.path_depth:
                raise CatalogError("path_depth")
            key = root + relative
            entry = self._nodes.get(key)
            if entry is None:
                # A link/file in a directory position must never be traversed
                # or hidden by a lower-priority root.
                for depth in range(len(root) + 1, len(key)):
                    work.charge()
                    parent = self._nodes.get(key[:depth])
                    if parent is not None and parent.kind != "dir":
                        raise CatalogError("non_directory_parent", parent.path)
                continue
            return self._follow(root, key, entry, work)
        raise CatalogError("missing_asset", reference)

    def _follow(self, root, key, entry, work):
        visited = set()
        while entry.kind == "link":
            work.charge()
            if key in visited:
                raise CatalogError("link_cycle", entry.path)
            if len(visited) >= self._limits.link_hops:
                raise CatalogError("link_limit", entry.path)
            visited.add(key)
            # Targets are explicit installation-relative virtual coordinates.
            # Validate every hop before lookup, even when both roots are approved.
            key = _key(_parts(entry.target, self._limits))
            if not _within(key, root):
                raise CatalogError("link_escape", entry.path)
            target = self._nodes.get(key)
            if target is None:
                raise CatalogError("missing_link_target", entry.path)
            entry = target
        if entry.kind != "file":
            raise CatalogError("not_file", entry.path)
        return entry.path
