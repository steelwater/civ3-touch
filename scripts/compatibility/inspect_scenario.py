"""Read-only framing proof for the single observed Conquests 12.7 scenario shape."""

from dataclasses import dataclass
from struct import unpack_from

from dcl import Limits as DecodeLimits, decode
from scenario_catalog import CatalogError, Limits as PathLimits, _parts

# Keep the two BICX minor versions independent. Order and cardinality identify
# this narrow sample shape. Ordinary payloads are skipped by their length word.
PROFILE = (
    ("BLDG", 27), ("CTZN", 4), ("CULT", 6), ("DIFF", 8), ("ERAS", 4),
    ("ESPN", 9), ("EXPR", 4), ("GOOD", 18), ("GOVT", 6), ("RULE", 1),
    ("PRTO", 31), ("RACE", 8), ("TECH", 46), ("TFRM", 13), ("TERR", 14),
    ("WSIZ", 5), ("FLAV", 1), ("WCHR", 1), ("WMAP", 1), ("TILE", 3780),
    ("CONT", 23), ("SLOC", 7), ("CITY", 0), ("UNIT", 55), ("CLNY", 0),
    ("GAME", 1), ("LEAD", 7),
)
DCL_LIMITS = DecodeLimits(32768, 300000, 1000000)
PATH_LIMITS = PathLimits()


class ScenarioError(ValueError):
    def __init__(self, code, offset):
        self.code = code
        self.offset = offset
        super().__init__(f"{code} at {offset}")


@dataclass(frozen=True)
class Evidence:
    sections: tuple
    eof: int
    field_offset: int
    root_lengths: tuple


def _root_lengths(field, offset):
    end = field.find(b"\0")
    if end < 0:
        raise ScenarioError("missing_terminator", offset)
    if any(field[end + 1:]):
        raise ScenarioError("nonzero_padding", offset + end + 1)
    if end == 0:
        return ()
    value = field[:end]
    if not value.isascii():
        raise ScenarioError("unsupported_encoding", offset)
    if value.count(b";") >= PATH_LIMITS.roots:
        raise ScenarioError("root_limit", offset)
    seen = set()
    spellings = {}
    lengths = []
    for token in value.decode("ascii").split(";"):
        try:
            parts = _parts(token, PATH_LIMITS)
        except CatalogError as exc:
            raise ScenarioError(exc.code, offset) from None
        key = tuple(part.lower() for part in parts)
        if key in seen:
            raise ScenarioError("duplicate_root", offset)
        if any(key[:len(other)] == other or other[:len(key)] == key for other in seen):
            raise ScenarioError("overlapping_roots", offset)
        for depth in range(1, len(parts) + 1):
            if spellings.setdefault(key[:depth], parts[:depth]) != parts[:depth]:
                raise ScenarioError("case_conflict", offset)
        seen.add(key)
        lengths.append(len(token))
        offset += len(token) + 1
    return tuple(lengths)


def inspect_decoded(data):
    if type(data) not in (bytes, bytearray):
        raise ScenarioError("invalid_input", 0)
    if len(data) > DCL_LIMITS.output_bytes:
        raise ScenarioError("output_limit", 0)
    cursor = 0

    def take(size):
        nonlocal cursor
        start = cursor
        if size > len(data) - start:
            raise ScenarioError("truncated", start)
        cursor += size
        return start

    def number():
        return unpack_from("<i", data, take(4))[0]

    take(736)
    if (data[:8] != b"BICXVER#" or unpack_from("<ii", data, 8) != (1, 720)
            or unpack_from("<ii", data, 24) != (12, 7)):
        raise ScenarioError("unsupported_header", 0)

    sections = []
    for tag, count in PROFILE:
        start = take(4)
        if data[start:cursor] != tag.encode("ascii"):
            raise ScenarioError("unexpected_section", start)
        if number() != count:
            raise ScenarioError("unsupported_count", start + 4)
        sections.append((tag, start, count))
        if tag == "FLAV":
            if number() != 7:
                raise ScenarioError("unsupported_flavors", cursor - 4)
            for _ in range(7):
                record = take(292)
                if unpack_from("<i", data, record + 260)[0] != 7:
                    raise ScenarioError("unsupported_relationships", record + 260)
            continue
        for _ in range(count):
            record = cursor
            length = number()
            if not 0 < length <= 8192:
                raise ScenarioError("record_length", record)
            take(length)
            if tag == "GAME":
                # The reference's two arrays each add one int per playable civ.
                # Only the seven-civ, 7389-byte payload was observed.
                if length != 7389 or unpack_from("<i", data, record + 12)[0] != 7:
                    raise ScenarioError("unsupported_game", record)
                field_offset = record + 120 + 4 * 7

    if cursor != len(data):
        raise ScenarioError("trailing_data", cursor)
    roots = _root_lengths(data[field_offset:field_offset + 5200], field_offset)
    return Evidence(tuple(sections), cursor, field_offset, roots)


def inspect_compressed(data):
    return inspect_decoded(decode(data, DCL_LIMITS))
