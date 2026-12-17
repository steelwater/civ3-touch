# Conquests 12.7 scenario profiles

14 December 2026 · [Slice 5 scope](https://github.com/steelwater/civ3-touch/issues/16) · [Control evidence](scenario-framing.md)

Three individually selected scenarios share the same section order. Their counts and offsets vary. All three declare one ASCII root. Real multiple-root syntax, original lookup precedence, asset existence and non-ASCII encoding remain unverified.

## Direct observations

The control and two owner-approved inputs came from the same English GOG Complete extraction associated with Conquests 1.22.0.0. [Installation provenance](formats.md) supplies that association. No internal GOG build ID was available. Exact inventory entry and size identified each candidate before decoding. Only the control had historical compressed and decoded SHA-256 values. Both matched. Candidate digest pairs established local repeatability, with no independent historical checksum. Each input decoded twice with matching SHA-256 pairs, BICX, one 720-byte VER# record, version 12.7 and identical reports.

Offsets are zero-based decoded bytes. Payload lengths exclude the four-byte length word. Field ranges exclude their end. GAME ends exactly at LEAD.

| Measurement | S4-01 | S5-01 | S5-02 |
|---|---:|---:|---:|
| Compressed bytes | 27873 | 23019 | 20672 |
| Slice 4 first unsupported count offset | none | 740 | 71797 |
| WMAP tag / payload / resource IDs | 71541 / 240 / 18 | 56155 / 252 / 21 | 71541 / 240 / 18 |
| Width × height | 90 × 84 | 60 × 120 | 60 × 60 |
| TILE records | 3780 | 3600 | 1800 |
| GAME tag / payload / playable count | 264352 / 7389 / 7 | 233377 / 7381 / 6 | 162015 / 7365 / 4 |
| Declaration field | [264508, 269708) | [233529, 238729) | [162159, 167359) |
| ASCII roots / token bytes / zero bytes after NUL | 1 / 11 / 5188 | 1 / 11 / 5188 | 1 / 17 / 5182 |
| LEAD tag | 271753 | 240770 | 169392 |
| Exact EOF | 272612 | 241504 | 169884 |

Ordered counts from offset 736 follow. FLAV counts groups, each with seven 292-byte entries and seven relationships per entry.

| Section order | S4-01 | S5-01 | S5-02 |
|---|---|---|---|
| BLDG CTZN CULT DIFF ERAS ESPN EXPR | 27 4 6 8 4 9 4 | 25 4 6 8 4 9 4 | 27 4 6 8 4 9 4 |
| GOOD GOVT RULE PRTO RACE TECH | 18 6 1 31 8 46 | 21 4 1 17 7 31 | 18 6 1 31 8 46 |
| TFRM TERR WSIZ FLAV WCHR WMAP | 13 14 5 1 1 1 | 13 14 5 1 1 1 | 13 14 5 1 1 1 |
| TILE CONT SLOC CITY UNIT CLNY GAME LEAD | 3780 23 7 0 55 0 1 7 | 3600 12 6 3 0 0 1 6 | 1800 12 4 0 14 0 1 4 |

## Reference evidence and limits

The pinned [reader](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs) and [WMAP layout](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Wmap.cs) put a 164-byte tail after eight bytes and R four-byte resource IDs. Height and width are at tail +4 and +24. The [GAME layout](scenario-framing.md) predicts 16 + 4C + 5304 + 4C + 2017 bytes including its word for C playable entries. The 5200-byte field begins at record +120 + 4C and ends immediately before the second array.

Keep the three complete count sequences together. Reject mixed sequences, unknown tags and extra bytes. R equals GOOD, C equals LEAD and width × height equals twice TILE in these samples. Use these as conservative profile checks only. Other positive dimension pairs with the same product can pass. No coordinate conversion or universal format rule is established. Ordinary record interiors remain opaque.

Retain the 32768-byte input, 300000-byte output, 1000000 decoder work units, 27 sections, at most 4080 declared entries including one FLAV group and 1–8192 bytes per ordinary payload. Keep 12.8 separate. Retain the [path restrictions](scenario-framing.md#inspection-limits). Semicolon splitting and ordered virtual resolution have only reference and synthetic support. No declaration reaches filesystem I/O.

## Private reproduction

Use only the three authorized inventory entries in the owner's ignored extraction. Stop on missing identity, symlinks, changed size or digest, unexpected header or the first unsupported boundary. Never substitute another file. For each entry independently, follow the [control procedure](scenario-framing.md#private-reproduction) with its expected input size above. For the two new entries compare both SHA-256 values between runs instead of using the control hashes. Keep decoded data in memory. Compare the two returned Evidence values, including sections, width, height, playable_count, field_offset, root_lengths and eof, against this matrix. Derive each GAME payload as LEAD offset minus GAME offset minus 12. Run the [synthetic tests](../testing.md) without private inputs.

The owner accepted Slice 5 on 15 December 2026 after [PR #18](https://github.com/steelwater/civ3-touch/pull/18) merged at `c0e3ba7`. The Slice 5 device waiver applies to that slice only. Milestone 8 remains In Progress and Milestone 7 remains Testing with device testing deferred until February 2027.

## Slice 6 TILE record boundaries

15 December 2026 · [Scope and decision](https://github.com/steelwater/civ3-touch/issues/19) · [Slice 5](https://github.com/steelwater/civ3-touch/issues/16)

**Objective.** Reject the first incorrectly sized TILE record even when the next record compensates for the difference. Keep its payload opaque.

**Reference.** The pinned [packed TILE structure](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Tile.cs) totals 49 bytes including the four-byte length word. The [reader](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs) advances by count times the packed size.

**Observed.** Every length word declared 45 payload bytes. Both passes matched compressed and decoded hashes, section boundaries and exact EOF. Ranges exclude the TILE tag and count and end at the CONT tag.

| ID | Records | Decoded record range | Bytes |
|---|---:|---:|---:|
| S4-01 | 3780 | [71801, 257021) | 185220 |
| S5-01 | 3600 | [56427, 232827) | 176400 |
| S5-02 | 1800 | [71801, 160001) | 88200 |

**Reproduction and acceptance.** In each authorized [private run](#private-reproduction), start eight bytes after the reported TILE tag. Check 49 bytes remain before CONT for each declared record, read the signed little-endian length at each step and advance 49 bytes only on 45. Require the cursor to equal CONT after the final record. Stop on the first mismatch. Never search for a replacement boundary.

**Synthetic checks.** Previously, adjacent 44- and 46-byte payloads could pass with the correct total span. Require rejection in both orders on all profiles at the first incorrect word, before consuming its payload. Retain the generic record budget errors and distinguish incomplete length words from truncated payloads. Run the full [host suite](../testing.md), source/vendor checks, Rust regressions and Android CI before owner review.

**Open questions.** A fixed stride identifies byte positions only. The [packed starting-location reference](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Sloc.cs) names X and Y. Coordinate origin, parity, row order, wrapping and the mapping to TILE indices remain unverified here. Equal-area dimension permutations can still pass the arithmetic check. Other count combinations remain unsupported. The three single-root observations provide no new evidence for multiple roots or original runtime precedence. Keep virtual lookup synthetic. Stop before new samples, coordinate semantics, filesystem resolution or gameplay.

### Slice 6 acceptance and integration

On 17 December 2026 the owner accepted the bounded host-only research and acknowledged that physical-device tests were not run. The [independent technical and security review](https://github.com/steelwater/civ3-touch/issues/19#issuecomment-7725358030) approved `68d7f4551f6c26b8601501ad60331b4d97856945` after a regression test confirmed that an invalid TILE length is rejected even when no payload follows. All 44 host tests and [required PR checks](https://github.com/steelwater/civ3-touch/actions/runs/49475418363/job/152305718113) passed.

[PR #20](https://github.com/steelwater/civ3-touch/pull/20) merged into main at [08df5c2](https://github.com/steelwater/civ3-touch/commit/08df5c218acb899898f8a33005316f273d454165) with the same tree as the reviewed commit. [Post-merge CI](https://github.com/steelwater/civ3-touch/actions/runs/49981892490) passed host regressions, source and vendor checks, Rust save/replay, Android build and lint, and development artifact packaging. Milestone 8 remains In Progress. Milestone 7 remains Testing with physical-device testing deferred until February 2027.
