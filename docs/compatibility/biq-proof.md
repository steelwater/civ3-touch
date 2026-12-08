# Milestone 8 Slice 2 — host BIQ inspection

[Authorized scope](https://github.com/steelwater/civ3-touch/issues/9) · [Roadmap](https://docs.google.com/document/d/149SobRRG_ZL3qq4fXuJ5KZG0R_l9vmf3NOmQ8W1TWlE/edit) · [Slice 1](https://github.com/steelwater/civ3-touch/pull/8).

Pass bounded raw bytes or one DCL stream to `inspect_biq.inspect(data)` in the host compatibility tools. Read files with a capped read, keeping private data local. The result contains section framing and selected fields. `BiqError` gives a stable code, decoded byte offset and field. A DCL failure retains its original bit diagnostic. No partial result is returned.

The profile requires BICX, one 720-byte VER# record, and version 12.8. Section tags are limited to those observed in the M6 candidate. GOOD, TECH, FLAV and a terminal GAME are required. Other observed tags are optional and inspected for framing only. Ordinary signed lengths exclude their own four bytes. GAME has one opaque record and must end at EOF. FLAV has one group, seven fixed 292-byte records and seven relationships per record, with the relationship count at offset 260. This is the observed profile, not a general FLAV or scenario parser.

Offsets below start at the record length word. Sources are the pinned OpenCiv3 [GOOD](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Good.cs) and [TECH](https://github.com/C7-Game/OpenCiv3/blob/6a8db067dc2c07ba28b5e648b4c6b0a0b771c769/QueryCiv3/BiqSections/Tech.cs) layouts and the [M6 observations](verification.md). No upstream implementation code is incorporated.

| Record | Selected data |
| --- | --- |
| GOOD, 88 payload bytes | Name +4 (24 bytes), category +60, prerequisite +76, food/shields/commerce +80/+84/+88 |
| TECH, 112 payload bytes | Name +4 (32 bytes), prerequisite slots +88/+92/+96/+100 |

Identity is the zero-based ordinal within its section. Names are bounded raw bytes through the first NUL and do not establish identity or encoding. References use signed 32-bit little-endian values. Only -1 denotes absence. Other values must index TECH. Forward references are permitted, and the selected profile rejects cycles. The GOOD category range 0–2 and nonnegative yields are observed-profile restrictions. Foreign indexes are never mapped to native IDs.

Limits default to 16 MiB of raw/decoded bytes, 18 distinct sections, 10,000 records per section, 1 MiB per ordinary record, and 100,000 framing/reference/graph work units. Fixed-size reads are checked before examining fields, opaque payloads are skipped without copies, and graph traversal is iterative. DCL input remains subject to its own input, output and work budgets. Budget overrides are intended for trusted host callers.

Run `python3 -m unittest discover -s scripts/compatibility -p 'test_*.py'`. Synthetic tests cover compressed and raw input, header/layout errors, truncation, trailing bytes, duplicate and unknown sections, FLAV, resource fields, references and work limits.

Reproduce the private comparison from the repository root. This prints only a verification result.

```sh
PYTHONPATH=scripts/compatibility python3 - <<'PY'
import hashlib
import json
from pathlib import Path
from dcl import Limits
from inspect_biq import inspect

docs = Path("docs/compatibility")
sample = next(item for item in json.loads((docs / "samples.json").read_text())
              if item["version"] == [12, 8])
with (Path("local-data/gog/app") / sample["path"]).open("rb") as source:
    data = source.read(Limits().input_bytes + 1)
assert (len(data), hashlib.sha256(data).hexdigest()) == (sample["bytes"], sample["sha256"])
result = inspect(data)
expected = json.loads((docs / "conquests-sections.json").read_text())
assert [(s.tag, s.offset, s.count, list(s.lengths)) for s in result.sections] == [
    (s["section"], s["offset"], s["count"], s["lengths"]) for s in expected
]
horses = result.resources[0]
assert horses.name == b"Horses" and horses.prerequisite == 4
assert result.technologies[horses.prerequisite].name == b"The Wheel"
print("18 sections and the recorded resource-to-technology reference match M6")
PY
```

The 12.8 sample remains a candidate rules file. The 12.7 scenario and other versions are outside this profile. This slice does not evaluate ignored field semantics, gameplay, scenario maps, mod media, or original SAV files. Slice 2 was developed on top of Slice 1 and retargeted to main after the decoder dependency merged. The owner waived physical-device testing for these two host-only slices in [issue #11](https://github.com/steelwater/civ3-touch/issues/11). The waiver excludes Milestone 7 and does not waive automated regression checks.
