"""Host-only PKWare DCL stream proof. Returns bytes only after exact completion."""

from dataclasses import dataclass

# Fixed format tables transcribed from Mark Adler's blast 1.3 reference.
# See dcl-reference-license.txt for provenance and the reference notice.
_LITERAL_LENGTHS = (
    11, 124, 8, 7, 28, 7, 188, 13, 76, 4, 10, 8, 12, 10, 12, 10, 8, 23, 8,
    9, 7, 6, 7, 8, 7, 6, 55, 8, 23, 24, 12, 11, 7, 9, 11, 12, 6, 7, 22, 5,
    7, 24, 6, 11, 9, 6, 7, 22, 7, 11, 38, 7, 9, 8, 25, 11, 8, 11, 9, 12,
    8, 12, 5, 38, 5, 38, 5, 11, 7, 5, 6, 21, 6, 10, 53, 8, 7, 24, 10, 27,
    44, 253, 253, 253, 252, 252, 252, 13, 12, 45, 12, 45, 12, 61, 12, 45,
    44, 173,
)
_LENGTH_BASE = (3, 2, 4, 5, 6, 7, 8, 9, 10, 12, 16, 24, 40, 72, 136, 264)


def _codebook(runs):
    lengths = [run & 15 for run in runs for _ in range((run >> 4) + 1)]
    # Sort symbols by width, then index, to assign canonical codes.
    codes = {}
    code = width = 0
    for symbol in sorted(range(len(lengths)), key=lengths.__getitem__):
        next_width = lengths[symbol]
        code <<= next_width - width
        width = next_width
        codes[width, code] = symbol
        code += 1
    return codes, width


_LITERAL = _codebook(_LITERAL_LENGTHS)
_LENGTH = _codebook((2, 35, 36, 53, 38, 23))
_DISTANCE = _codebook((2, 20, 53, 230, 247, 151, 248))


@dataclass(frozen=True)
class Limits:
    input_bytes: int = 4 * 1024 * 1024
    output_bytes: int = 16 * 1024 * 1024
    work: int = 48 * 1024 * 1024  # one unit per input bit or emitted byte


class DecodeError(ValueError):
    def __init__(self, code, bit_offset):
        self.code = code
        self.bit_offset = bit_offset
        super().__init__(f"{code} at bit {bit_offset}")


class _Reader:
    def __init__(self, data, work):
        self.data = data
        self.offset = 0
        self.work = work

    def charge(self, amount):
        if amount > self.work:
            raise DecodeError("work_limit", self.offset)
        self.work -= amount

    def bits(self, count):
        if self.offset + count > len(self.data) * 8:
            raise DecodeError("truncated", self.offset)
        self.charge(count)
        index, shift = divmod(self.offset, 8)
        self.offset += count
        # No read-ahead: slice only the bytes spanned by the requested bits.
        size = (shift + count + 7) // 8
        word = int.from_bytes(self.data[index:index + size], "little")
        return (word >> shift) & ((1 << count) - 1)

    def symbol(self, table):
        codes, max_width = table
        start = self.offset
        code = 0
        for width in range(1, max_width + 1):
            # DCL stores inverted canonical code bits in transmission order.
            code = (code << 1) | (self.bits(1) ^ 1)
            symbol = codes.get((width, code))
            if symbol is not None:
                return symbol
        raise DecodeError("invalid_code", start)


def decode(data: bytes, limits: Limits = Limits()) -> bytes:
    """Decode one stream. Unused bits in the final byte are format padding."""
    if any(type(value) is not int or value < 0 for value in
           (limits.input_bytes, limits.output_bytes, limits.work)):
        raise ValueError("DCL budgets must be nonnegative integers")
    if len(data) > limits.input_bytes:
        raise DecodeError("input_limit", 0)

    reader = _Reader(data, limits.work)
    literal_mode = reader.bits(8)
    if literal_mode not in (0, 1):
        raise DecodeError("literal_mode", 0)
    dictionary_bits = reader.bits(8)
    if dictionary_bits not in (4, 5, 6):
        raise DecodeError("dictionary_mode", 8)

    output = bytearray()
    while True:
        if reader.bits(1) == 0:
            literal = reader.symbol(_LITERAL) if literal_mode else reader.bits(8)
            length = 1
        else:
            symbol = reader.symbol(_LENGTH)
            extra = max(0, symbol - 7)
            length = _LENGTH_BASE[symbol] + reader.bits(extra)
            if length == 519:
                consumed = (reader.offset + 7) // 8
                if consumed != len(data):
                    raise DecodeError("trailing_data", consumed * 8)
                return bytes(output)

            distance_bits = 2 if length == 2 else dictionary_bits
            distance = (reader.symbol(_DISTANCE) << distance_bits)
            distance += reader.bits(distance_bits) + 1
            if distance > len(output):
                raise DecodeError("invalid_distance", reader.offset)

        if length > limits.output_bytes - len(output):
            raise DecodeError("output_limit", reader.offset)
        reader.charge(length)
        if length == 1:
            output.append(literal)
        else:
            for _ in range(length):
                output.append(output[-distance])
