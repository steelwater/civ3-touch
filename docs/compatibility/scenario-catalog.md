# Milestone 8 Slice 3 — virtual scenario catalog and asset paths

[Authorized scope](https://github.com/steelwater/civ3-touch/issues/11) · [Roadmap](https://docs.google.com/document/d/149SobRRG_ZL3qq4fXuJ5KZG0R_l9vmf3NOmQ8W1TWlE/edit).

`ScenarioCatalog(roots, entries)` accepts in-memory tuples of explicit installation-relative virtual roots and synthetic `Entry` records. `candidates()` returns paths, optional asset directory metadata and profile status. `resolve(reference)` returns a canonical virtual file path or raises `CatalogError` with a stable diagnostic code. There is no filesystem adapter.

## Discovery and precedence

The caller supplies ordered roots, such as `("Mods/Example", "Base")`. Roots cannot overlap. Entries must be strict descendants of one root. Discovery includes regular manifest files whose names end in `.biq` after ASCII case folding. Entries sort by root priority, then by folded path. A real directory node with the same stem alongside the candidate is reported when present. The same-stem convention is provisional. Link aliases are eligible for asset resolution only. Caller-supplied `BICX 12.8` is a candidate rules profile marker rather than a byte inspection result. Other or unspecified profiles receive `unsupported_profile`.

Asset references are relative to each root. Lookup picks the first matching file or virtual file link in the declared root order. An absent name can fall back. A directory where a file is expected, a file/link ancestor, or a broken or unsafe link stops lookup in that root and reports the error. Duplicate entries and ASCII case conflicts anywhere in one virtual directory invalidate the catalog, including conflicts in implicit directory names. Matching names across disjoint roots are resolved by explicit precedence.

## Containment and limits

Paths use single forward slashes and conservative ASCII components. Absolute, drive, UNC, backslash, empty, dot or parent segments, control and non-ASCII characters, device names, and trailing spaces or dots are rejected. ASCII case folding is the sole normalization. Each virtual link target is an installation-relative path and must stay within the link's root even when another root is approved. Each hop is validated before lookup. Cycles, missing targets, and directory-link traversal fail closed. Regular and implicit directory entries cannot shadow each other. These are virtual containment rules. They do not establish live filesystem race or symlink safety.

Default caps are 16 roots, 4,096 manifest entries, 1 MiB of textual content and metadata units, 240 ASCII bytes and 16 components per path, 16 link hops, and 100,000 work units per indexing, catalog or resolution call. Manifest accounting includes root text, path and kind text, profile text, and link target text with a conservative UTF-8 ceiling for non-ASCII input. Iteration and intermediate structures are bounded by entry, component and work budgets. Catalog sort size is bounded by the entry budget. Budget overrides are for trusted callers. Errors on malformed input follow manifest order, and valid discovery results are independent of entry order.

## Evidence and limits

Run `python3 -m unittest discover -s scripts/compatibility -p 'test_*.py'`. Test fixtures cover precedence, ordering, unsupported profiles, root boundaries, missing assets, duplicate entries, component-level case collisions, malformed paths, direct and indirect link escapes, link cycles and limits. The no-filesystem test fails if the proof attempts to open a filesystem path.

Milestone 6 observed path conventions in the [reference implementation](formats.md#scenarios-mods-and-android-paths). The search order and name rules here are provisional. The rules identity of the 12.8 sample remains unconfirmed. The 12.7 scenario, playable scenarios, production mod loading, Android document-tree resolution and original SAV import are outside this slice. No engine, native save, or Android integration is introduced.

## Integration and acceptance

Milestone 8 remains In Progress. Slices 1 and 2 were integrated in [PR #8](https://github.com/steelwater/civ3-touch/pull/8) and [PR #10](https://github.com/steelwater/civ3-touch/pull/10), with [Slice 1 main CI](https://github.com/steelwater/civ3-touch/actions/runs/47967956992) and [Slice 2 main CI](https://github.com/steelwater/civ3-touch/actions/runs/47970133489). Slice 3 merged in [PR #12](https://github.com/steelwater/civ3-touch/pull/12) at `fe2047e`. The owner accepted its host-only scope on 9 December 2026 and waived physical-device testing. The reviewed head `1dd6e34` passed independent security review, 35 host compatibility tests, 29 Rust workspace tests, and [required PR CI](https://github.com/steelwater/civ3-touch/actions/runs/47971130558). See the [post-merge main run](https://github.com/steelwater/civ3-touch/actions/runs/48188961253) for integration verification. Milestone 7 remains Testing with physical-device testing deferred until February 2027.

The [Slice 4 proposal](https://drive.google.com/file/d/1w6GVqK2BpQaJLVUIloAi05I8EtgFc7cc/view) was approved on 9 December 2026. See the [Slice 4 findings and formal acceptance](scenario-framing.md#acceptance).
