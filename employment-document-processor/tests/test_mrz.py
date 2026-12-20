from datetime import date

import pytest

from passport_cv.mrz import MRZError, parse_td3


def _with_check_digit(value: str) -> str:
    weights = (7, 3, 1)
    def char_value(char):
        if char == "<":
            return 0
        if char.isdigit():
            return int(char)
        return ord(char) - ord("A") + 10
    return str(sum(char_value(c) * weights[i % 3] for i, c in enumerate(value)) % 10)


def sample_mrz():
    line1 = "P<UTOERIKSSON<<ANNA<MARIA".ljust(44, "<")
    line2 = "L898902C3" + "0" + "UTO" + "740812" + "2" + "F" + "120415" + "9" + "ZE184226B<<<<<" + "10"
    # Build valid check digits and composite checksum for deterministic parser tests.
    line2 = line2[:9] + _with_check_digit(line2[:9]) + line2[10:13] + line2[13:19] + _with_check_digit(line2[13:19]) + line2[20:27] + _with_check_digit(line2[21:27]) + line2[28:43]
    composite = line2[0:10] + line2[13:20] + line2[21:43]
    line2 = line2[:43] + _with_check_digit(composite)
    return [line1, line2]


def test_rejects_wrong_number_of_lines():
    with pytest.raises(MRZError):
        parse_td3(["P<INVALID"])


def test_rejects_wrong_line_length():
    with pytest.raises(MRZError):
        parse_td3(["P<" + "<" * 42, "<" * 43])


def test_parses_name_and_dates():
    data = parse_td3(sample_mrz(), reference_year=2026)
    assert data.surname == "ERIKSSON"
    assert data.given_names == "ANNA MARIA"
    assert data.date_of_birth == date(1974, 8, 12)
    assert data.expiry_date == date(2032, 4, 15)


def test_rejects_corrupt_passport_check_digit():
    lines = sample_mrz()
    lines[1] = "X" + lines[1][1:]
    with pytest.raises(MRZError):
        parse_td3(lines, reference_year=2026)
