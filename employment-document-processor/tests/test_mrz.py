from datetime import date

import pytest

from hireflow.mrz import MRZError, check_digit, parse_td3


LINE_1 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<"
LINE_2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def _line_with_birth_date(line: str, birth_date: str) -> str:
    chars = list(line)
    chars[13:19] = birth_date
    chars[19] = check_digit(birth_date)
    composite = "".join(chars[0:10] + chars[13:20] + chars[21:43])
    chars[43] = check_digit(composite)
    return "".join(chars)


def test_known_icao_check_digit_example():
    assert check_digit("L898902C3") == "6"


def test_parses_known_td3_sample():
    passport = parse_td3(
        LINE_1,
        LINE_2,
        reference_date=date(2026, 1, 1),
    )

    assert passport.document_number == "L898902C3"
    assert passport.issuer == "UTO"
    assert passport.nationality == "UTO"
    assert passport.full_name == "ANNA MARIA ERIKSSON"
    assert passport.date_of_birth == date(1974, 8, 12)
    assert passport.date_of_expiry == date(2012, 4, 15)
    assert passport.sex == "F"


def test_rejects_wrong_line_length():
    with pytest.raises(MRZError, match="exactly 44"):
        parse_td3(LINE_1, LINE_2[:-1], reference_date=date(2026, 1, 1))


def test_rejects_invalid_passport_number_check_digit():
    corrupted = LINE_2[:9] + "7" + LINE_2[10:]
    with pytest.raises(MRZError, match="passport-number check digit"):
        parse_td3(LINE_1, corrupted, reference_date=date(2026, 1, 1))


def test_rejects_invalid_optional_data_check_digit():
    corrupted = LINE_2[:42] + "2" + LINE_2[43:]
    with pytest.raises(MRZError, match="optional-data check digit"):
        parse_td3(LINE_1, corrupted, reference_date=date(2026, 1, 1))


def test_rejects_invalid_composite_check_digit():
    corrupted = LINE_2[:-1] + ("1" if LINE_2[-1] != "1" else "2")
    with pytest.raises(MRZError, match="composite check digit"):
        parse_td3(LINE_1, corrupted, reference_date=date(2026, 1, 1))


def test_refuses_ambiguous_birth_century():
    ambiguous = _line_with_birth_date(LINE_2, "160101")
    with pytest.raises(MRZError, match="century is ambiguous"):
        parse_td3(LINE_1, ambiguous, reference_date=date(2026, 1, 1))
