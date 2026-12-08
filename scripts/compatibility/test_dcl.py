import random
import unittest

from dcl import DecodeError, Limits, decode


def bits(value, width):
    return "".join(str((value >> index) & 1) for index in range(width))


def stream(tokens, literal_mode=0, dictionary_bits=4):
    body = tokens + "1" + "0000000" + "11111111"
    return bytes((literal_mode, dictionary_bits)) + bytes(
        int(body[index:index + 8][::-1], 2)
        for index in range(0, len(body), 8)
    )


def literal(value):
    return "0" + bits(value, 8)


class DclTest(unittest.TestCase):
    def assert_failure(self, data, code, offset, limits=Limits()):
        with self.assertRaises(DecodeError) as raised:
            decode(data, limits)
        self.assertEqual((raised.exception.code, raised.exception.bit_offset), (code, offset))

    def test_reference_vector_and_overlapping_copy(self):
        self.assertEqual(decode(bytes.fromhex("00 04 82 24 25 8f 80 7f")), b"AIAIAIAIAIAIA")
        repeat_518 = "1" + "0000000" + bits(254, 8) + "11" + bits(0, 4)
        self.assertEqual(decode(stream(literal(65) + repeat_518)), b"A" * 519)

    def test_coded_literals_and_longest_code(self):
        self.assertEqual(decode(stream("0100011" + "0" * 14, literal_mode=1)), b"A\xff")

    def test_all_dictionary_modes_and_length_two_distance_width(self):
        for width in (4, 5, 6):
            with self.subTest(width=width):
                history = bytes(range(256)) * (1 << (width - 2))
                tokens = "".join(literal(value) for value in history)
                # A length-three match at the maximum distance for this dictionary.
                tokens += "111" + "00000000" + bits((1 << width) - 1, width)
                # A length-two match uses exactly two distance extension bits.
                tokens += "1101" + "11" + bits(0, 2)
                self.assertEqual(decode(stream(tokens, dictionary_bits=width)),
                                 history + b"\x00\x01\x02\x02\x02")

    def test_rejects_invalid_header_and_backward_reference(self):
        self.assert_failure(b"\x02\x04", "literal_mode", 0)
        for value in (0, 3, 7, 255):
            self.assert_failure(bytes((0, value)), "dictionary_mode", 8)
        self.assert_failure(stream("1101" + "11" + "00"), "invalid_distance", 24)

    def test_all_proper_prefixes_are_truncated(self):
        example = bytes.fromhex("00 04 82 24 25 8f 80 7f")
        for size in range(len(example)):
            with self.subTest(size=size), self.assertRaisesRegex(DecodeError, "^truncated at bit"):
                decode(example[:size])

    def test_only_padding_bits_in_final_byte_are_accepted(self):
        empty = stream("")
        self.assertEqual(decode(empty), b"")
        short = stream(literal(65))
        self.assertEqual(decode(short[:-1] + bytes((short[-1] | 0x80,))), b"A")
        for suffix in (b"\x00", b"junk", short):
            self.assert_failure(short + suffix, "trailing_data", len(short) * 8)
            self.assert_failure(empty + suffix, "trailing_data", len(empty) * 8)

    def test_exact_budget_boundaries(self):
        data = stream(literal(65))
        self.assertEqual(decode(data, Limits(len(data), 1, 42)), b"A")
        self.assert_failure(data, "input_limit", 0, Limits(input_bytes=len(data) - 1))
        self.assert_failure(data, "output_limit", 25, Limits(output_bytes=0))
        self.assert_failure(data, "work_limit", 33, Limits(work=41))

    def test_copy_is_budgeted_before_expansion(self):
        repeat = "1" + "0000000" + bits(254, 8) + "11" + bits(0, 4)
        data = stream(literal(65) + repeat * 40)
        self.assert_failure(data, "output_limit", 47, Limits(output_bytes=518))
        self.assert_failure(data, "work_limit", 47, Limits(work=565))

    def test_arbitrary_short_streams_have_deterministic_results(self):
        rng = random.Random(20261208)
        limits = Limits(output_bytes=512, work=4096)

        def outcome(sample):
            try:
                return decode(sample, limits)
            except DecodeError as error:
                return error.code, error.bit_offset, str(error)

        for index in range(512):
            sample = bytes((index % 2, 4 + index % 3)) + bytes(
                rng.randrange(256) for _ in range(index % 24)
            )
            self.assertEqual(outcome(sample), outcome(sample))


if __name__ == "__main__":
    unittest.main()
