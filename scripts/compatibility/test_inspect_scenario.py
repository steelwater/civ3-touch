import unittest
from struct import pack, pack_into
from unittest.mock import patch

from inspect_scenario import PROFILES, ScenarioError, inspect_decoded
from scenario_catalog import CatalogError, Entry, ScenarioCatalog
from test_inspect_biq import flavors, header


def fixture(value=b"", first_size=1, profile=0):
    data = bytearray(header((12, 7)))
    offsets = {}
    counts = PROFILES[profile]
    for tag, count in counts.items():
        offsets[tag] = len(data)
        if tag == "FLAV":
            data.extend(flavors())
            continue
        data.extend(tag.encode() + pack("<i", count))
        for i in range(count):
            size = first_size if (tag, i) == ("BLDG", 0) else 1
            if tag == "TILE":
                payload = bytes(45)
            elif tag == "WMAP":
                resources = counts["GOOD"]
                payload = bytearray(168 + 4 * resources)
                pack_into("<i", payload, 0, resources)
                pack_into("<i", payload, len(payload) - 160, 60)
                pack_into("<i", payload, len(payload) - 140, counts["TILE"] // 30)
            elif tag == "GAME":
                civs = counts["LEAD"]
                payload = bytearray(12 + 4 * civs + 5304 + 4 * civs + 2017)
                pack_into("<i", payload, 8, civs)
                field = 116 + 4 * civs
                payload[field:field + len(value)] = value
            else:
                payload = bytes(size)
            data.extend(pack("<i", len(payload)) + payload)
    return data, offsets


class ScenarioTest(unittest.TestCase):
    def test_empty_and_ordered_declarations_are_redacted(self):
        for value, lengths in [(b"", ()), (b"Second;A", (6, 1))]:
            data, offsets = fixture(value)
            with patch("builtins.open", side_effect=AssertionError("unexpected I/O")):
                result = inspect_decoded(bytes(data))
            self.assertEqual(result.root_lengths, lengths)
            self.assertEqual(result.field_offset, offsets["GAME"] + 156)
            self.assertEqual(result.eof, len(data))
            self.assertEqual(len(result.sections), 27)
        roots = ("Second", "A")
        entries = tuple(Entry(root + "/Tile") for root in roots)
        self.assertEqual(ScenarioCatalog(roots, entries).resolve("Tile"), "Second/Tile")
        self.assertEqual(ScenarioCatalog(roots[::-1], entries).resolve("Tile"), "A/Tile")

    def test_three_count_sequences_reach_exact_eof_and_preserve_root_order(self):
        for index, civs, tiles, width in [(0, 7, 3780, 126), (1, 6, 3600, 120), (2, 4, 1800, 60)]:
            data, off = fixture(b"North;E", profile=index)
            with patch("builtins.open", side_effect=AssertionError("unexpected I/O")):
                report = inspect_decoded(data)
            self.assertEqual(report.playable_count, civs)
            self.assertEqual(report.field_offset + 5200 + 4 * civs + 2017, off["LEAD"])
            self.assertEqual(report.root_lengths, (5, 1))
            self.assertEqual(report.width, width)
            self.assertEqual(report.height, 60)
            self.assertEqual(report.width * report.height, tiles * 2)
            self.assertEqual(report.eof, len(data))

    def test_tile_lengths_cannot_compensate_for_each_other(self):
        for profile in range(3):
            data, off = fixture(profile=profile)
            first = off["TILE"] + 8
            for pos in (first, first + 49, off["CONT"] - 98):
                for size in (44, 46):
                    changed = data.copy()
                    pack_into("<i", changed, pos, size)
                    pack_into("<i", changed, pos + 4 + size, 90 - size)
                    with self.assertRaises(ScenarioError) as error:
                        inspect_decoded(changed)
                    self.assertEqual((error.exception.code, error.exception.offset),
                                     ("tile_length", pos))

    def test_last_tile_stops_at_a_bad_length_or_incomplete_payload(self):
        data, off = fixture()
        last = off["CONT"] - 49
        for end, offset in [(last + 3, last), (last + 48, last + 4)]:
            with self.assertRaises(ScenarioError) as error:
                inspect_decoded(data[:end])
            self.assertEqual((error.exception.code, error.exception.offset), ("truncated", offset))
        pack_into("<i", data, last, 46)
        for changed in (data, data[:last + 4]):
            with self.assertRaises(ScenarioError) as error:
                inspect_decoded(changed)
            self.assertEqual((error.exception.code, error.exception.offset), ("tile_length", last))

    def test_mixed_counts_and_invalid_dynamic_ranges_stop_at_the_first_error(self):
        data, off = fixture(profile=1)
        world = off["WMAP"] + 8
        game = off["GAME"] + 8
        for pos, value, code, expected in [
            (off["GOOD"] + 4, 18, "unsupported_count", off["GOOD"] + 4),
            (off["TILE"] + 4, 2147483647, "unsupported_count", off["TILE"] + 4),
            (world, 1, "unsupported_map", world),
            (world + 4, -1, "unsupported_map", world),
            (world + 4, 2147483647, "unsupported_map", world),
            (world + 96, 0, "invalid_dimensions", world),
            (world + 116, 2147483647, "tile_mismatch", off["TILE"] + 4),
            (game, 7380, "unsupported_game", game),
            (game, 7382, "unsupported_game", game),
            (game + 12, 2147483647, "unsupported_game", game),
            (game + 12, -1, "unsupported_game", game),
        ]:
            changed = data.copy()
            pack_into("<i", changed, pos, value)
            for _ in range(2):
                with self.assertRaises(ScenarioError) as error:
                    inspect_decoded(changed)
                self.assertEqual((error.exception.code, error.exception.offset), (code, expected))
        for end in (world + 5, game + 16, off["LEAD"] - 1):
            with self.assertRaisesRegex(ScenarioError, "^truncated"):
                inspect_decoded(data[:end])

    def test_ambiguous_declarations_agree_with_virtual_manifest_policy(self):
        for roots, code in [(("Root/A", "root/B"), "case_conflict"),
                            (("A", "A/B"), "overlapping_roots"),
                            (("A/B", "A"), "overlapping_roots")]:
            with self.assertRaisesRegex(ScenarioError, "^" + code):
                inspect_decoded(fixture(";".join(roots).encode())[0])
            with self.assertRaisesRegex(CatalogError, "^" + code):
                ScenarioCatalog(roots, ())

    def test_field_rejects_ambiguous_and_unsafe_declarations(self):
        for value, code in [
            (b"a\x00x", "nonzero_padding"), (b"a" * 5200, "missing_terminator"),
            (b"\xff", "unsupported_encoding"), (b"a;A", "duplicate_root"),
            (b"abc;", "unsafe_path"), (b"/a", "unsafe_path"), (b"../a", "unsafe_path"),
            (b"a\\b", "unsafe_path"), (b"\\\\server", "unsafe_path"), (b"C:/a", "unsafe_path"),
            (b"con.txt", "unsafe_path"), (b"a.", "unsafe_path"), (b"a//b", "unsafe_path"),
            (b"a"*241, "path_length"), (b"a/"*16+b"a", "path_depth"),
            (b"a;"*16+b"a", "root_limit"),
        ]:
            with self.subTest(code=code, length=len(value)):
                with self.assertRaises(ScenarioError) as error:
                    inspect_decoded(fixture(value)[0])
                self.assertEqual(error.exception.code, code)

    def test_exact_path_and_record_budgets(self):
        for value in (b"a"*240, b"a/"*15+b"a", b";".join(str(i).encode() for i in range(16))):
            self.assertTrue(inspect_decoded(fixture(value, 8192)[0]).root_lengths)
        with self.assertRaisesRegex(ScenarioError, "^record_length"):
            inspect_decoded(fixture(first_size=8193)[0])

    def test_first_invalid_boundary_has_a_stable_diagnostic(self):
        data, off = fixture()
        for pos, replacement, code, expected in [
            (28, pack("<i", 8), "unsupported_header", 0),
            (off["CTZN"], b"BLDG", "unexpected_section", off["CTZN"]),
            (736, b"ZZZZ", "unexpected_section", 736),
            (740, pack("<i", -1), "unsupported_count", 740),
            (744, pack("<i", -1), "record_length", 744),
            (off["FLAV"]+8, pack("<i", 6), "unsupported_flavors", off["FLAV"]+8),
            (off["FLAV"]+272, pack("<i", 6), "unsupported_relationships", off["FLAV"]+272),
            (off["GAME"]+20, pack("<i", 6), "unsupported_game", off["GAME"]+8),
        ]:
            changed = data.copy()
            changed[pos:pos+len(replacement)] = replacement
            with self.assertRaises(ScenarioError) as error:
                inspect_decoded(changed)
            self.assertEqual((error.exception.code, error.exception.offset), (code, expected))
        for changed, code in [(data[:-1], "truncated"), (data + b"!", "trailing_data"),
                              (bytes(300001), "output_limit")]:
            with self.assertRaisesRegex(ScenarioError, "^" + code):
                inspect_decoded(changed)
