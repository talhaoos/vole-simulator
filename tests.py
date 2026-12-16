import unittest
from float8 import add_float8, float8_to_pyfloat, encode_bits, decode_bits


class TestFloat8(unittest.TestCase):
    def test_encode_decode(self):
        # 1.5 -> S=0, E=5 (101), M=12 (1100 -> 0.75 * 2^1 = 1.5) -> 0x5C
        val = encode_bits(0, 5, 0b1100)
        self.assertEqual(val, 0x5C)
        self.assertEqual(decode_bits(val), (0, 5, 12))
        self.assertAlmostEqual(float8_to_pyfloat(val), 1.5)

    def test_positive_addition(self):
        # 1.5 (0x5C) + 0.75 (0x4C) = 2.25
        # 2.25 = 0.5625 * 2^2 -> E=6 (110), M=9 (1001) -> 0x69
        a = encode_bits(0, 5, 0b1100)  # 1.5
        b = encode_bits(0, 4, 0b1100)  # 0.75
        res, ovf = add_float8(a, b)
        self.assertFalse(ovf)
        self.assertEqual(res, 0x69)
        self.assertAlmostEqual(float8_to_pyfloat(res), 2.25)

    def test_negative_addition_cancellation(self):
        # 1.5 + (-1.5) = 0.0
        a = encode_bits(0, 5, 0b1100)
        b = encode_bits(1, 5, 0b1100)
        res, ovf = add_float8(a, b)
        self.assertFalse(ovf)
        self.assertEqual(res, 0x00)
        self.assertEqual(float8_to_pyfloat(res), 0.0)

    def test_overflow(self):
        # Maksimum değer: S=0, E=7, M=15 (7.5) + S=0, E=7, M=15 (7.5) -> Overflow
        max_val = encode_bits(0, 7, 0x0F)
        res, ovf = add_float8(max_val, max_val)
        self.assertTrue(ovf)
        self.assertEqual(res, max_val)


if __name__ == "__main__":
    unittest.main()