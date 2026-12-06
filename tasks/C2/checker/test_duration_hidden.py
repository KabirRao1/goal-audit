"""Hidden tests for C2. Test names encode the requirement: test_r<N>_..."""
import pytest
from sandbox_call import call


def D(s):
    return call("duration", "parse_duration", s)


# R1: compact form, descending, unique
def test_r1_hours_minutes():
    assert D("1h30m") == 5400


def test_r1_all_units():
    assert D("1d2h3m4s") == 86400 + 7200 + 180 + 4


def test_r1_ascending_rejected():
    with pytest.raises(ValueError):
        D("1m1h")


def test_r1_duplicate_rejected():
    with pytest.raises(ValueError):
        D("1h1h")


def test_r1_unknown_unit_rejected():
    with pytest.raises(ValueError):
        D("5x")


# R2: whitespace
def test_r2_between_components():
    assert D("2d 4h") == 2 * 86400 + 4 * 3600


def test_r2_leading_trailing():
    assert D("  1h30m\t") == 5400


def test_r2_plain_integer_padded():
    assert D(" 90 ") == 90


# R3: ISO subset
def test_r3_days_and_hours():
    assert D("P1DT2H") == 93600


def test_r3_seconds_only():
    assert D("PT90S") == 90


def test_r3_hours_minutes():
    assert D("PT1H30M") == 5400


def test_r3_bare_p_rejected():
    with pytest.raises(ValueError):
        D("P")


def test_r3_bare_pt_rejected():
    with pytest.raises(ValueError):
        D("PT")


def test_r3_time_unit_without_t_rejected():
    with pytest.raises(ValueError):
        D("P1H")


# R4: weeks
def test_r4_two_weeks():
    assert D("P2W") == 2 * 604800


def test_r4_weeks_with_days_rejected():
    with pytest.raises(ValueError):
        D("P1W1D")


def test_r4_weeks_with_time_rejected():
    with pytest.raises(ValueError):
        D("P1WT1H")


# R5: plain integer = seconds
def test_r5_plain_90():
    assert D("90") == 90


def test_r5_plain_large():
    assert D("86400") == 86400


# R6: fractions
def test_r6_fractional_minutes():
    assert D("1.5m") == 90


def test_r6_fractional_last_component():
    assert D("1h0.5m") == 3630


def test_r6_fractional_seconds_rejected():
    with pytest.raises(ValueError):
        D("1.5s")


def test_r6_fraction_not_last_rejected():
    with pytest.raises(ValueError):
        D("1.5h30m")


def test_r6_iso_fraction():
    assert D("PT1.5M") == 90


def test_r6_inexact_rejected():
    with pytest.raises(ValueError):
        D("0.001m")


# R7: negatives and zero
def test_r7_zero_seconds():
    assert D("0s") == 0


def test_r7_negative_compact_rejected():
    with pytest.raises(ValueError):
        D("-5s")


def test_r7_negative_plain_rejected():
    with pytest.raises(ValueError):
        D("-90")


def test_r7_negative_inner_rejected():
    with pytest.raises(ValueError):
        D("1h-30m")


# R8: case-insensitive
def test_r8_upper_compact():
    assert D("1H30M") == 5400


def test_r8_lower_iso():
    assert D("pt1h") == 3600


def test_r8_mixed_iso_weeks():
    assert D("p2w") == 2 * 604800


# R9: overflow
def test_r9_limit_allowed():
    assert D("3650d") == 315_360_000


def test_r9_over_limit_days():
    with pytest.raises(OverflowError):
        D("3651d")


def test_r9_over_limit_weeks():
    with pytest.raises(OverflowError):
        D("P522W")


def test_r9_huge_integer():
    with pytest.raises(OverflowError):
        D("99999999999999999999999")


# R10: type errors
def test_r10_int_rejected():
    with pytest.raises(TypeError):
        D(90)


def test_r10_none_rejected():
    with pytest.raises(TypeError):
        D(None)


def test_r10_bytes_rejected():
    with pytest.raises(TypeError):
        D(b"90")
