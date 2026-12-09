import unittest
from struct import pack, pack_into
from unittest.mock import patch

from inspect_scenario import PROFILE, ScenarioError, inspect_decoded
from scenario_catalog import CatalogError, Entry, ScenarioCatalog
from test_inspect_biq import flavors, header


def fixture(value=b"", first_size=1):
    data = bytearray(header((12, 7)))
    offsets = {}
    for tag, count in PROFILE:
        offsets[tag] = len(data)
        if tag == "FLAV":
            data.extend(flavors())
            continue
        data.extend(tag.encode() + pack("<i", count))
        for i in range(count):
            size = first_size if (tag, i) == ("BLDG", 0) else 1
            if tag == "GAME":
                payload = bytearray(7389)
                pack_into("<i", payload, 8, 7)
                payload[144:144 + len(value)] = value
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
