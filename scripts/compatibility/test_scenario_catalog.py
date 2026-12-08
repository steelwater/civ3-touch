import unittest
from dataclasses import replace
from unittest.mock import patch

from scenario_catalog import CatalogError, Entry, Limits, ScenarioCatalog


ROOTS = ("Mods/First", "Mods/Second")
FIRST, SECOND = ROOTS


def file(root, path, profile=None):
    return Entry(f"{root}/{path}", profile=profile)


def link(root, path, target):
    return Entry(f"{root}/{path}", "link", target)


class ScenarioCatalogTest(unittest.TestCase):
    def assert_error(self, code, action):
        with self.assertRaises(CatalogError) as raised:
            action()
        self.assertEqual(raised.exception.code, code)

    def test_candidate_order_and_association_are_provisional(self):
        entries = (
            file(SECOND, "A.biq", "BICX 12.7"),
            file(FIRST, "Zulu.BIQ", "BICX 12.8"),
            file(FIRST, "Zulu/Art/Tile.pcx"),
            file(FIRST, "Alpha.biq"),
            file(FIRST, "Alpha"),
            link(FIRST, "Alias.biq", f"{FIRST}/Zulu.BIQ"),
            file(FIRST, "Old.sav"),
        )
        result = ScenarioCatalog(ROOTS, entries).candidates()
        self.assertEqual(result, ScenarioCatalog(ROOTS, entries[::-1]).candidates())
        self.assertEqual([row.path for row in result],
                         [f"{FIRST}/Alpha.biq", f"{FIRST}/Zulu.BIQ", f"{SECOND}/A.biq"])
        self.assertEqual([row.asset_directory for row in result], [None, f"{FIRST}/Zulu", None])
        self.assertEqual([row.profile_status for row in result],
                         ["unsupported_profile", "candidate_rules_profile", "unsupported_profile"])

    def test_precedence_and_case_fold_with_same_leaf_under_distinct_roots(self):
        entries = tuple(file(root, "Art/Tile.pcx") for root in ROOTS)
        self.assertEqual(ScenarioCatalog(ROOTS, entries).resolve("art/TILE.PCX"), entries[0].path)
        self.assertEqual(ScenarioCatalog(ROOTS[::-1], entries).resolve("Art/Tile.pcx"), entries[1].path)
        fallback = ScenarioCatalog(ROOTS, entries[1:])
        self.assertEqual(fallback.resolve("Art/Tile.pcx"), entries[1].path)
        self.assert_error("missing_asset", lambda: fallback.resolve("Art/Other.pcx"))

    def test_rejects_duplicate_name_case_conflicts_and_non_directory_parents(self):
        same = file(FIRST, "Art/Tile.pcx")
        for code, other in (
            ("ambiguous_entry", same),
            ("case_conflict", file(FIRST, "Art/tile.PCX")),
            ("case_conflict", file(FIRST, "art/Other.pcx")),
            ("non_directory_parent", file(FIRST, "Art")),
        ):
            for entries in ((same, other), (other, same)):
                with self.subTest(code=code, entries=entries):
                    self.assert_error(code, lambda: ScenarioCatalog(ROOTS, entries))

    def test_rejects_unsafe_paths_at_lookup_and_manifest_ingress(self):
        catalog = ScenarioCatalog(ROOTS, ())
        for path in ("", ".", "..", "../Art", "Art/../A", "Art/./A",
                     "/Art", "//server/share", "C:/Art", "C:Art",
                     r"C:\Art", r"\\server\share", r"Art\A", "Art//A", "Art/",
                     "Art/A:stream", "Art/A\0", "Art/A\n", "Art/A.", "Art/A ",
                     "Art/ A", "Art/NUL.txt", "Art/é", "Art／A", "%2e%2e/Art"):
            with self.subTest(path=path):
                self.assert_error("unsafe_path", lambda: catalog.resolve(path))
                self.assert_error("unsafe_path", lambda: ScenarioCatalog(ROOTS, (file(FIRST, path),)))

    def test_roots_use_component_boundaries_and_reject_overlap(self):
        self.assert_error("outside_roots", lambda: ScenarioCatalog(ROOTS, (file(FIRST + "Else", "A"),)))
        self.assert_error("overlapping_roots", lambda: ScenarioCatalog((FIRST, FIRST.lower()), ()))
        self.assert_error("overlapping_roots", lambda: ScenarioCatalog((FIRST, FIRST + "/Art"), ()))
        self.assert_error("case_conflict", lambda: ScenarioCatalog((FIRST, "mods/Third"), ()))

    def test_file_links_resolve_only_within_their_own_root(self):
        valid = (
            link(FIRST, "Art/A", f"{FIRST}/Shared/B"),
            link(FIRST, "Shared/B", f"{FIRST}/Shared/C"),
            file(FIRST, "Shared/C"),
        )
        self.assertEqual(ScenarioCatalog(ROOTS, valid).resolve("Art/A"), f"{FIRST}/Shared/C")
        for target in (f"{SECOND}/Art/B", f"{FIRST}Else/Art/B", "Private/Sound"):
            with self.subTest(target=target):
                broken = (*valid[:1], link(FIRST, "Shared/B", target), file(SECOND, "Art/A"))
                catalog = ScenarioCatalog(ROOTS, broken)
                self.assert_error("link_escape", lambda: catalog.resolve("Art/A"))
                self.assert_error("link_escape", lambda: catalog.resolve("Shared/B"))

    def test_links_fail_closed_on_unsafe_target_missing_target_cycles_and_directories(self):
        cases = (
            ("unsafe_path", (link(FIRST, "A", "../secret"),)),
            ("unsafe_path", (link(FIRST, "A", r"C:\secret"),)),
            ("missing_link_target", (link(FIRST, "A", f"{FIRST}/Missing"),)),
            ("link_cycle", (link(FIRST, "A", f"{FIRST}/a"),)),
            ("link_cycle", (link(FIRST, "A", f"{FIRST}/B"), link(FIRST, "B", f"{FIRST}/A"))),
            ("not_file", (link(FIRST, "A", f"{FIRST}/Art"), file(FIRST, "Art/Tile"))),
        )
        for code, entries in cases:
            with self.subTest(code=code, entries=entries):
                catalog = ScenarioCatalog(ROOTS, (*entries, file(SECOND, "A")))
                self.assert_error(code, lambda: catalog.resolve("A"))

        catalog = ScenarioCatalog(ROOTS, (
            link(FIRST, "Art", f"{FIRST}/Shared"), file(SECOND, "Art/Tile"),
        ))
        self.assert_error("non_directory_parent", lambda: catalog.resolve("Art/Tile"))

    def test_exact_budget_boundaries(self):
        entries = (file("R", "A"),)
        limits = Limits(manifest_bytes=10, entries=1, roots=1, path_bytes=3, path_depth=2, work=4)
        self.assertEqual(ScenarioCatalog(("R",), entries, limits).resolve("A"), "R/A")
        for field, value, code in (
            ("manifest_bytes", 9, "manifest_limit"), ("entries", 0, "entry_limit"),
            ("roots", 0, "root_limit"), ("path_bytes", 2, "path_length"),
            ("path_depth", 1, "path_depth"), ("work", 3, "work_limit"),
        ):
            self.assert_error(code, lambda: ScenarioCatalog(("R",), entries, replace(limits, **{field: value})))

        links = (link("R", "A", "R/B"), link("R", "B", "R/C"), file("R", "C"))
        self.assertEqual(ScenarioCatalog(("R",), links, Limits(link_hops=2)).resolve("A"), "R/C")
        self.assert_error("link_limit", lambda: ScenarioCatalog(("R",), links, Limits(link_hops=1)).resolve("A"))

    def test_manifest_proof_does_not_open_paths(self):
        with (patch("builtins.open", side_effect=AssertionError("open")),
              patch("os.open", side_effect=AssertionError("os.open"))):
            catalog = ScenarioCatalog(("R",), (file("R", "A.biq"),))
            self.assertEqual(catalog.candidates()[0].path, "R/A.biq")
            self.assertEqual(catalog.resolve("A.biq"), "R/A.biq")


if __name__ == "__main__":
    unittest.main()
