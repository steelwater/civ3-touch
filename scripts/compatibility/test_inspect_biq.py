import unittest
from dataclasses import replace
from struct import pack, pack_into

from dcl import DecodeError, Limits as DclLimits
from inspect_biq import BiqError, HEADER_BYTES, Limits, inspect
from test_dcl import literal, stream


def header(version=(12, 8)):
    data = bytearray(HEADER_BYTES)
    data[:8] = b"BICXVER#"
    pack_into("<ii", data, 8, 1, 720)
    pack_into("<ii", data, 24, *version)
    return bytes(data)


def section(tag, *records):
    return tag + pack("<i", len(records)) + b"".join(
        pack("<i", len(record)) + record for record in records
    )


def good(reference=1, category=2, yields=(0, 1, 1)):
    data = bytearray(88)
    data[:5] = b"Ore A"
    pack_into("<i", data, 56, category)
    pack_into("<4i", data, 72, reference, *yields)
    return bytes(data)


def tech(name, references=(-1, -1, -1, -1)):
    data = bytearray(112)
    data[:len(name)] = name
    pack_into("<4i", data, 84, *references)
    return bytes(data)


def flavors():
    record = bytearray(292)
    pack_into("<i", record, 260, 7)
    return b"FLAV" + pack("<ii", 1, 7) + bytes(record) * 7


GOOD = section(b"GOOD", good(), good(-1))
TECH = section(b"TECH", tech(b"Early", (-1, -1, -1, 1)), tech(b"Later"))
FLAV = flavors()
GAME = section(b"GAME", b"g")
VALID = header() + GOOD + TECH + FLAV + GAME
FLAV_START = HEADER_BYTES + len(GOOD) + len(TECH)


class BiqInspectionTest(unittest.TestCase):
    def assert_failure(self, data, code, offset, field, limits=Limits()):
        errors = []
        for _ in range(2):
            with self.assertRaises(BiqError) as raised:
                inspect(data, limits)
            error = raised.exception
            errors.append((error.code, error.offset, error.field, str(error)))
        self.assertEqual(errors, [(code, offset, field, f"{code} at byte {offset} ({field})")] * 2)

    def test_forward_references_and_absence_in_raw_and_compressed_input(self):
        parsed = inspect(VALID)
        dcl = stream("".join(literal(byte) for byte in VALID))
        self.assertEqual(inspect(dcl), parsed)
        self.assertEqual(parsed.resources[0].prerequisite, 1)
        self.assertIsNone(parsed.resources[1].prerequisite)
        self.assertEqual(parsed.technologies[0].prerequisites, (None, None, None, 1))
        self.assertEqual([t.index for t in parsed.technologies], [0, 1])
        self.assertEqual(parsed.technologies[1].name, b"Later")
        self.assertEqual(parsed.sections[2].offset, FLAV_START)
        self.assertEqual((parsed.sections[2].count, parsed.sections[2].lengths), (7, (292,)))
        with self.assertRaisesRegex(DecodeError, "^trailing_data"):
            inspect(dcl + b"\0")

    def test_requires_exact_version_and_header_layout(self):
        self.assert_failure(header((12, 7)), "unsupported_version", 24, "VER#")
        self.assert_failure(b"BICQ" + VALID[4:], "unsupported_header", 0, "VER#")
        self.assert_failure(VALID[:4] + b"VEX#" + VALID[8:], "unsupported_header", 4, "VER#")
        self.assert_failure(VALID[:8] + pack("<i", 2) + VALID[12:], "unsupported_layout", 8, "VER#")

    def test_rejects_unknown_duplicate_missing_and_trailing_sections(self):
        self.assert_failure(header() + b"UNIT", "unknown_section", HEADER_BYTES, "section.tag")
        self.assert_failure(header() + GOOD * 2, "duplicate_section", HEADER_BYTES + len(GOOD), "GOOD")
        self.assert_failure(VALID[:-len(GAME)], "missing_section", len(VALID) - len(GAME), "GAME")
        self.assert_failure(VALID + b"\0", "trailing_data", len(VALID), "GAME")
        self.assert_failure(VALID + GAME, "trailing_data", len(VALID), "GAME")

    def test_no_truncated_prefix_is_accepted(self):
        for size in range(len(VALID)):
            with self.subTest(size=size), self.assertRaises(BiqError):
                inspect(VALID[:size])

    def test_flavor_group_record_and_relationship_counts(self):
        for offset, field in ((4, "groups"), (8, "count"), (12 + 260, "relationship_count")):
            damaged = bytearray(VALID)
            pack_into("<i", damaged, FLAV_START + offset, -1 if offset != 4 else 2)
            self.assert_failure(bytes(damaged), "unsupported_layout",
                                FLAV_START + offset, "FLAV." + field)

    def test_rejects_invalid_record_counts_lengths_and_selected_fields(self):
        self.assert_failure(header() + b"GOOD" + pack("<i", -1), "invalid_count",
                            HEADER_BYTES + 4, "GOOD.count")
        self.assert_failure(header() + section(b"GOOD", b""), "invalid_length",
                            HEADER_BYTES + 8, "GOOD.length")
        self.assert_failure(header() + section(b"GOOD", b"a"), "unsupported_length",
                            HEADER_BYTES + 8, "GOOD.length")
        bad = header() + section(b"GOOD", good(category=3)) + TECH + FLAV + GAME
        self.assert_failure(bad, "unsupported_category", HEADER_BYTES + 68, "GOOD.category")
        bad = header() + section(b"GOOD", good(yields=(0, -1, 0))) + TECH + FLAV + GAME
        self.assert_failure(bad, "unsupported_yield", HEADER_BYTES + 92, "GOOD.shields")

    def test_rejects_out_of_range_bad_sentinels_and_cycles(self):
        for value in (-2, 2):
            bad = header() + section(b"GOOD", good(value)) + TECH + FLAV + GAME
            self.assert_failure(bad, "invalid_reference", HEADER_BYTES + 84, "GOOD.prerequisite")
            bad_tech = section(b"TECH", tech(b"One", (-1, -1, -1, value)), tech(b"Two"))
            self.assert_failure(header() + GOOD + bad_tech + FLAV + GAME, "invalid_reference",
                                HEADER_BYTES + len(GOOD) + 108, "TECH.prerequisite4")
        for second in (0, 1):
            cycle = section(b"TECH", tech(b"One", (1, -1, -1, -1)),
                            tech(b"Two", (second, -1, -1, -1)))
            self.assert_failure(header() + GOOD + cycle + FLAV + GAME, "prerequisite_cycle",
                                HEADER_BYTES + len(GOOD), "TECH.prerequisites")

    def test_limits_apply_before_record_processing(self):
        defaults = Limits()
        self.assert_failure(b"x" * (DclLimits().output_bytes + 1), "input_limit", 0, "container")
        self.assert_failure(VALID, "section_limit", HEADER_BYTES + len(GOOD), "TECH",
                            replace(defaults, sections=1))
        self.assert_failure(VALID, "count_limit", HEADER_BYTES + 4, "GOOD.count",
                            replace(defaults, records_per_section=1))
        self.assert_failure(VALID, "record_limit", HEADER_BYTES + 8, "GOOD.length",
                            replace(defaults, record_bytes=87))
        self.assert_failure(VALID, "work_limit", HEADER_BYTES + 8, "GOOD",
                            replace(defaults, work=1))
        self.assert_failure(VALID, "work_limit", HEADER_BYTES + 84, "GOOD.prerequisite",
                            replace(defaults, work=16))


if __name__ == "__main__":
    unittest.main()
