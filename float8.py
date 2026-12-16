BIAS = 4
MAX_EXP = 7
MANTISSA_BITS = 4


def decode_bits(byte_val: int) -> tuple[int, int, int]:
    byte_val &= 0xFF
    sign = (byte_val >> 7) & 0x01
    exponent = (byte_val >> 4) & 0x07
    mantissa = byte_val & 0x0F
    return sign, exponent, mantissa


def encode_bits(sign: int, exponent: int, mantissa: int) -> int:
    return ((sign & 0x01) << 7) | ((exponent & 0x07) << 4) | (mantissa & 0x0F)


def float8_to_pyfloat(byte_val: int) -> float:
    sign, exponent, mantissa = decode_bits(byte_val)
    if exponent == 0 and mantissa == 0:
        return 0.0

    frac = mantissa / 16.0
    val = frac * (2.0 ** (exponent - BIAS))
    return -val if sign else val


def add_float8(byte_a: int, byte_b: int) -> tuple[int, bool]:
    s1, e1, m1 = decode_bits(byte_a)
    s2, e2, m2 = decode_bits(byte_b)

    if e1 == 0 and m1 == 0:
        return (byte_b & 0xFF), False
    if e2 == 0 and m2 == 0:
        return (byte_a & 0xFF), False

    shift_pad = 8
    m1_ext = m1 << shift_pad
    m2_ext = m2 << shift_pad

    if e1 > e2:
        diff = e1 - e2
        m2_ext >>= diff
        exp_res = e1
    elif e2 > e1:
        diff = e2 - e1
        m1_ext >>= diff
        exp_res = e2
    else:
        exp_res = e1

    if s1 == s2:
        s_res = s1
        m_res = m1_ext + m2_ext
    else:
        if m1_ext >= m2_ext:
            s_res = s1
            m_res = m1_ext - m2_ext
        else:
            s_res = s2
            m_res = m2_ext - m1_ext

    if m_res == 0:
        return 0x00, False

    upper_limit = 1 << (MANTISSA_BITS + shift_pad)
    lower_limit = 1 << (MANTISSA_BITS - 1 + shift_pad)

    overflow = False

    while m_res >= upper_limit:
        m_res >>= 1
        exp_res += 1

    while m_res < lower_limit and exp_res > 0:
        m_res <<= 1
        exp_res -= 1

    if exp_res > MAX_EXP:
        overflow = True
        return encode_bits(s_res, MAX_EXP, 0x0F), overflow

    if exp_res < 0 or (exp_res == 0 and m_res < lower_limit):
        return 0x00, False

    final_mantissa = (m_res >> shift_pad) & 0x0F

    if final_mantissa == 0:
        return 0x00, False

    return encode_bits(s_res, exp_res, final_mantissa), overflow