# Milestone 8 Slice 1 — host DCL stream proof

Scope approved 8 December 2026. [Roadmap](https://docs.google.com/document/d/149SobRRG_ZL3qq4fXuJ5KZG0R_l9vmf3NOmQ8W1TWlE/edit) and [slice proposal](https://drive.google.com/file/d/1MbluqTFqsCx0_PFz1c5Op5ef2UTax3KF/view).

The standard-library Python decoder accepts one PKWare DCL stream, with either literal mode and all three dictionary sizes. It checks the prior-output distance and supports overlapping copies. Success requires the end marker and exact consumption in bytes. Unused bits of the marker's final byte are padding. Any subsequent whole byte, including zero or another stream, fails. The proof neither parses BIQ sections nor establishes content authenticity.

Default budgets are 4 MiB compressed input, 16 MiB decoded output, and 48 Mi work units. One unit is charged per requested input bit or emitted byte. A match is budgeted before any of its bytes are copied. Errors carry a stable code and zero-based bit offset. Decoded bytes are returned only on success. The API takes in-memory bytes. A file-reading caller must cap its own read at the input budget plus one byte before calling the decoder. Budget overrides are for trusted callers.

The fixed format tables come from [Mark Adler's blast 1.3 reference](https://github.com/madler/zlib/tree/v1.3.1/contrib/blast). The [notice](../../scripts/compatibility/dcl-reference-license.txt) preserves attribution. No external package or runtime is added.

Run the host suites from the repository root:

```sh
python3 -m unittest discover -s scripts/compatibility -p 'test_*.py'
```

The tests cover both literal modes, all dictionary sizes, overlapping copies, bad modes/distances, truncated prefixes, padding, trailing bytes, budget boundaries and deterministic outcomes. The fixed DCL prefix trees are complete, so an arbitrary bit pattern given sufficient input yields a symbol. Truncated symbols and invalid match distances are the malformed payload cases.

Private verification used the four samples in [samples.json](samples.json) under `local-data/gog/app`. All compressed and decoded lengths and SHA-256 digests matched the M6 record. Each sample rejected an appended zero byte at its original end offset. Reproduce locally:

```sh
PYTHONPATH=scripts/compatibility python3 - <<'PY'
import hashlib
import json
from pathlib import Path
from dcl import DecodeError, Limits, decode

root = Path("local-data/gog/app")
for sample in json.loads(Path("docs/compatibility/samples.json").read_text()):
    with (root / sample["path"]).open("rb") as source:
        data = source.read(Limits().input_bytes + 1)
    assert (len(data), hashlib.sha256(data).hexdigest()) == (sample["bytes"], sample["sha256"])
    output = decode(data)
    assert (len(output), hashlib.sha256(output).hexdigest()) == (
        sample["decoded_bytes"], sample["decoded_sha256"]
    )
    try:
        decode(data + bytes(1))
    except DecodeError as error:
        assert (error.code, error.bit_offset) == ("trailing_data", len(data) * 8)
    else:
        raise AssertionError("accepted trailing input")
    print(sample["version"], "matches reference and rejects trailing input")
PY
```

The public suites contain synthetic bytes only. This host proof has no Android entry point and does not touch native save contracts or engine code. Slice 2 requires separate approval.
