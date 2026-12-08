"""Inspect the observed Conquests BICX 12.8 rules profile on the host."""

from collections import deque
from dataclasses import dataclass
from struct import unpack_from

import dcl
from inspect_header import HEADER_BYTES

# Only these sections were framed in the M6 12.8 candidate.
SECTIONS = frozenset(b"BLDG CTZN CULT DIFF ERAS ESPN EXPR GOOD GOVT RULE PRTO RACE "
                     b"TECH TFRM TERR WSIZ FLAV GAME".split())
REQUIRED = frozenset((b"GOOD", b"TECH", b"FLAV", b"GAME"))
MAX_BYTES = dcl.Limits().output_bytes


@dataclass(frozen=True)
class Limits:
    sections: int = len(SECTIONS)
    records_per_section: int = 10_000
    record_bytes: int = 1024 * 1024
    work: int = 100_000


class BiqError(ValueError):
    def __init__(self, code, offset, field):
        self.code = code
        self.offset = offset
        self.field = field
        super().__init__(f"{code} at byte {offset} ({field})")


@dataclass(frozen=True)
class Section:
    tag: str
    offset: int
    count: int
    lengths: tuple[int, ...]


@dataclass(frozen=True)
class Resource:
    index: int
    name: bytes
    category: int
    food: int
    shields: int
    commerce: int
    prerequisite: int | None


@dataclass(frozen=True)
class Technology:
    index: int
    name: bytes
    prerequisites: tuple[int | None, ...]


@dataclass(frozen=True)
class Inspection:
    sections: tuple[Section, ...]
    resources: tuple[Resource, ...]
    technologies: tuple[Technology, ...]


class _Reader:
    def __init__(self, data, limits):
        self.data = data
        self.offset = 0
        self.limits = limits
        self.work = limits.work

    def charge(self, offset, field):
        if self.work <= 0:
            raise BiqError("work_limit", offset, field)
        self.work -= 1

    def take(self, size, field):
        start = self.offset
        if size > len(self.data) - start:
            raise BiqError("truncated", start, field)
        self.offset += size
        return start

    def number(self, field):
        return unpack_from("<i", self.data, self.take(4, field))[0]

    def records(self, tag, count):
        lengths = set()
        records = []
        for _ in range(count):
            start = self.offset
            self.charge(start, tag)
            length = self.number(f"{tag}.length")
            if length <= 0:
                raise BiqError("invalid_length", start, f"{tag}.length")
            if length > self.limits.record_bytes:
                raise BiqError("record_limit", start, f"{tag}.length")
            expected = {"GOOD": 88, "TECH": 112}.get(tag)
            if expected is not None and length != expected:
                raise BiqError("unsupported_length", start, f"{tag}.length")
            self.take(length, tag)
            lengths.add(length)
            if expected is not None:
                records.append(start)
        return tuple(sorted(lengths)), records

    def flavors(self, groups):
        if groups != 1:
            raise BiqError("unsupported_layout", self.offset - 4, "FLAV.groups")
        start = self.offset
        count = self.number("FLAV.count")
        if count != 7:
            raise BiqError("unsupported_layout", start, "FLAV.count")
        if count > self.limits.records_per_section:
            raise BiqError("count_limit", start, "FLAV.count")
        if 292 > self.limits.record_bytes:
            raise BiqError("record_limit", self.offset, "FLAV")
        for _ in range(count):
            self.charge(self.offset, "FLAV")
            record = self.take(292, "FLAV")
            if unpack_from("<i", self.data, record + 260)[0] != 7:
                raise BiqError("unsupported_layout", record + 260, "FLAV.relationship_count")
        return count


def _reference(reader, offset, count, field):
    reader.charge(offset, field)
    value = unpack_from("<i", reader.data, offset)[0]
    if value == -1:
        return None
    if not 0 <= value < count:
        raise BiqError("invalid_reference", offset, field)
    return value


def _selected_records(reader, good, tech, tech_offset):
    data = reader.data
    resources = []
    for index, start in enumerate(good):
        category = unpack_from("<i", data, start + 60)[0]
        if category not in (0, 1, 2):
            raise BiqError("unsupported_category", start + 60, "GOOD.category")
        reference = _reference(reader, start + 76, len(tech), "GOOD.prerequisite")
        yields = unpack_from("<iii", data, start + 80)
        for field, offset, value in zip(("food", "shields", "commerce"), (80, 84, 88), yields):
            if value < 0:
                raise BiqError("unsupported_yield", start + offset, f"GOOD.{field}")
        name = data[start + 4:start + 28].split(b"\0", 1)[0]
        resources.append(Resource(index, name, category, *yields, reference))

    technologies = []
    dependents = [[] for _ in tech]
    pending = []
    for index, start in enumerate(tech):
        references = tuple(
            _reference(reader, start + offset, len(tech), f"TECH.prerequisite{slot}")
            for slot, offset in enumerate((88, 92, 96, 100), 1)
        )
        name = data[start + 4:start + 36].split(b"\0", 1)[0]
        technologies.append(Technology(index, name, references))
        for reference in references:
            if reference is not None:
                dependents[reference].append(index)
        pending.append(sum(reference is not None for reference in references))

    # Iterative topological walk. Duplicate edges still balance their counts.
    ready = deque(index for index, count in enumerate(pending) if count == 0)
    visited = 0
    while ready:
        index = ready.popleft()
        reader.charge(tech[index], "TECH.prerequisites")
        visited += 1
        for child in dependents[index]:
            pending[child] -= 1
            if pending[child] == 0:
                ready.append(child)
    if visited != len(tech):
        raise BiqError("prerequisite_cycle", tech_offset, "TECH.prerequisites")
    return tuple(resources), tuple(technologies)


def inspect(data: bytes, limits: Limits = Limits()) -> Inspection:
    """Inspect raw BICX or DCL data. Results are returned only after validation."""
    if len(data) > MAX_BYTES:
        raise BiqError("input_limit", 0, "container")
    if data[:1] in (b"\0", b"\1"):
        data = dcl.decode(data)
    reader = _Reader(data, limits)
    reader.take(HEADER_BYTES, "VER#")
    if data[:8] != b"BICXVER#":
        raise BiqError("unsupported_header", 0 if data[:4] != b"BICX" else 4, "VER#")
    if unpack_from("<ii", data, 8) != (1, 720):
        raise BiqError("unsupported_layout", 8, "VER#")
    if unpack_from("<ii", data, 24) != (12, 8):
        raise BiqError("unsupported_version", 24, "VER#")

    seen = set()
    sections = []
    selected = {}
    tech_offset = 0
    while reader.offset < len(data):
        start = reader.take(4, "section.tag")
        tag_bytes = data[start:start + 4]
        if tag_bytes not in SECTIONS:
            raise BiqError("unknown_section", start, "section.tag")
        tag = tag_bytes.decode("ascii")
        if tag_bytes in seen:
            raise BiqError("duplicate_section", start, tag)
        if len(seen) >= limits.sections:
            raise BiqError("section_limit", start, tag)
        seen.add(tag_bytes)
        reader.charge(start, tag)
        count = reader.number(f"{tag}.count")
        if count < 0 or (tag in ("GOOD", "TECH") and count == 0):
            raise BiqError("invalid_count", start + 4, f"{tag}.count")
        if count > limits.records_per_section:
            raise BiqError("count_limit", start + 4, f"{tag}.count")
        if tag == "FLAV":
            count = reader.flavors(count)
            lengths = (292,)
        else:
            if tag == "GAME" and count != 1:
                raise BiqError("unsupported_layout", start + 4, "GAME.count")
            lengths, records = reader.records(tag, count)
            if records:
                selected[tag] = records
            if tag == "TECH":
                tech_offset = start
        sections.append(Section(tag, start, count, lengths))
        if tag == "GAME" and reader.offset != len(data):
            raise BiqError("trailing_data", reader.offset, "GAME")

    missing = REQUIRED - seen
    if missing:
        raise BiqError("missing_section", reader.offset, min(missing).decode("ascii"))
    resources, technologies = _selected_records(reader, selected["GOOD"], selected["TECH"], tech_offset)
    return Inspection(tuple(sections), resources, technologies)
