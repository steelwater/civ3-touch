# Conquests 12.7 scenario framing

Milestone 8 Slice 4, 9 December 2026. The English GOG M6 scenario (private ID S4-01) can be walked from its BICX header through its last LEAD record. One declared asset root occupies a bounded field in GAME. The probe returns root lengths in declaration order. It never returns their spellings or opens a path. [Issue #13](https://github.com/steelwater/civ3-touch/issues/13) · [M6 source and build provenance](formats.md).

| Question | Direct observation on S4-01 | Limit |
| --- | --- | --- |
| Identity | 27,873 compressed bytes decode to 272,612 bytes. Both SHA-256 values match M6. BICX, one 720-byte VER# record, version 12.7. | One bundled scenario. Conquests executable metadata 1.22.0.0 is associated installation evidence. |
| Section framing | First tag at 736. The probe's PROFILE lists all 27 tags and counts in order. Ordinary record payload lengths exclude the four-byte length. CITY and CLNY have zero records. TILE contains 3,780 records. | Payload internals remain opaque except for the fields described here. |
| FLAV | Offset 69,421. One group of seven 292-byte records, each with relationship count seven at +260. WCHR starts at 71,477. | This branch was measured independently on 12.7. |
| GAME and EOF | GAME starts at 264,352. Its single length word at 264,360 declares 7,389 payload bytes. LEAD starts at 271,753 and its seven records finish at 272,612, exactly EOF. | The separate 12.8 candidate ends with GAME and has 18 sections. Its active rules identity remains provisional. |
| Declared roots | Signed little-endian count seven at record +12. Field spans decoded offsets [264508, 269708). One 11-byte ASCII token precedes NUL and 5,188 zero padding bytes. It satisfies the virtual path policy. | No separator or high byte occurs in this sample. Original encoding, multiple-root behavior, precedence and existence on disk remain unverified. |

The pinned [reference reader](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/Biq.cs) inserts an array of four-byte IDs after the first 16 bytes of GAME and a second array after the next 5,304 bytes. Its fixed tail is 2,017 bytes. The [packed GAME layout](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Game.cs) places a 5,200-byte field at packed offset 120. With seven IDs, its disk offset is record +148. The predicted total of 16 + 5,304 + 2,017 + 2 × 28 = 7,393 bytes agrees with the observed length including its word. The field location and interpretation have both structural and reference evidence. Semicolon splitting has reference and synthetic evidence only.

## Inspection limits

The host probe accepts one DCL stream up to 32,768 input bytes, 300,000 decoded bytes and 1,000,000 decoder work units. The fixed section/count sequence bounds record iterations independently of input. Ordinary records must have 1–8,192 payload bytes and fit the remaining buffer. The reader consumes every section before classifying the declaration. Unknown, duplicate or reordered tags fail at the first unexpected tag. Opaque record framing validates extent only.

The field must terminate within 5,200 bytes with zero padding. An empty field yields zero roots. The synthetic semicolon convention preserves token order, permits up to 16 ASCII paths of 240 bytes and 16 components each, and rejects empty components, traversal, backslashes, absolute/drive/UNC syntax, control bytes, reserved device names, trailing spaces/dots case-insensitive duplicate or overlapping roots, and inconsistent case in shared components. Slash is the virtual component separator. The observed token contains no separator. All field work is bounded by the fixed field width and token limits. Filesystem containment and asset lookup require separate evidence.

## Private reproduction

From the repository root, use the M6 manifest and the owner's ignored local installation. The operator chooses the input from that trusted manifest. Only numeric evidence is printed. Run twice to verify repeatability.

```sh
PYTHONPATH=scripts/compatibility python3 - <<'PY'
import hashlib
import json
from pathlib import Path
from dcl import decode
from inspect_scenario import DCL_LIMITS, inspect_decoded

manifest = json.loads(Path("docs/compatibility/samples.json").read_text())
sample, = [s for s in manifest if s["version"] == [12, 7]]
with (Path("local-data/gog/app") / sample["path"]).open("rb") as source:
    raw = source.read(DCL_LIMITS.input_bytes + 1)
assert (len(raw), hashlib.sha256(raw).hexdigest()) == (sample["bytes"], sample["sha256"])
decoded = decode(raw, DCL_LIMITS)
assert (len(decoded), hashlib.sha256(decoded).hexdigest()) == (
    sample["decoded_bytes"], sample["decoded_sha256"])
report = inspect_decoded(decoded)
assert (len(report.sections), report.eof, report.field_offset, report.root_lengths) == (
    27, 272612, 264508, (11,))
print(len(report.sections), report.eof, report.field_offset, report.root_lengths)
PY
```

Run the [synthetic regression suites](../testing.md) for malformed inputs and policy boundaries. Device testing was waived for this host-only slice. A later slice could compare a separately authorized 12.7 scenario with multiple declared roots against the same pinned layout. Original runtime precedence would additionally require a controlled original-game comparison.

## Acceptance

The owner accepted this host-only research scope on 11 December 2026 and confirmed the Slice 4 physical-device testing waiver. [PR #15](https://github.com/steelwater/civ3-touch/pull/15) integrated reviewed head `17c7cba954364ef7aa7d9fc93964c4596a10cb9f` into `main` at `7a66bef327e55b1681a772eaffdc6452c07d7bb1`. The required [PR check](https://github.com/steelwater/civ3-touch/actions/runs/48195179949) and [post-merge CI](https://github.com/steelwater/civ3-touch/actions/runs/48677258779) passed, including host compatibility, Rust save/replay, source and vendor policy, and Android build/lint. [Issue #13](https://github.com/steelwater/civ3-touch/issues/13) records the scope and verification.

Milestone 8 remains **In Progress**. Milestone 7 remains **Testing**, with physical-device testing deferred until February 2027. The owner subsequently authorized [Slice 5](https://github.com/steelwater/civ3-touch/issues/16) and two additional samples. See the [three-profile comparison](scenario-profiles.md) for the current probe limits.
