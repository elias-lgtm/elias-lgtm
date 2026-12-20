"""Parsing and validation for ICAO TD3 passport machine-readable zones."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


class MRZError(ValueError):
    """Raised when passport MRZ data is invalid or cannot be resolved safely."""


_WEIGHTS = (7, 3, 1)
_ALLOWED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<")


@dataclass(frozen=True, slots=True)
class PassportData:
    """Validated fields extracted from a two-line TD3 passport MRZ."""

    document_number: str
    issuer: str
    nationality: str
    date_of_birth: date
    sex: str
    date_of_expiry: date
    surname: str
    given_names: str
    optional_data: str

    @property
    def full_name(self) -> str:
        """Return the MRZ name in readable order."""
        return " ".join(part for part in (self.given_names, self.surname) if part)


def _character_value(character: str) -> int:
    if character == "<":
        return 0
    if character.isdigit():
        return int(character)
    if "A" <= character <= "Z":
        return ord(character) - ord("A") + 10
    raise MRZError(f"Unsupported MRZ character: {character!r}")


def check_digit(value: str) -> str:
    """Calculate an ICAO MRZ check digit using the repeating 7-3-1 weights."""
    total = sum(
        _character_value(character) * _WEIGHTS[index % len(_WEIGHTS)]
        for index, character in enumerate(value)
    )
    return str(total % 10)


def _normalize_line(value: str, line_number: int) -> str:
    line = "".join(value.upper().split())
    if len(line) != 44:
        raise MRZError(
            f"TD3 line {line_number} must contain exactly 44 characters; "
            f"received {len(line)}."
        )
    invalid = sorted(set(line) - _ALLOWED)
    if invalid:
        raise MRZError(
            f"TD3 line {line_number} contains unsupported characters: "
            f"{', '.join(invalid)}."
        )
    return line


def _validate_check_digit(value: str, supplied: str, field_name: str) -> None:
    if not supplied.isdigit():
        raise MRZError(f"The {field_name} check digit is not numeric.")
    expected = check_digit(value)
    if supplied != expected:
        raise MRZError(
            f"The {field_name} check digit is invalid "
            f"(expected {expected}, received {supplied})."
        )


def _birth_date(raw: str, reference_date: date, max_age_years: int = 110) -> date:
    """Resolve YYMMDD only when one plausible century remains."""
    if len(raw) != 6 or not raw.isdigit():
        raise MRZError("The date-of-birth field must contain six digits.")

    year_part = int(raw[:2])
    month = int(raw[2:4])
    day = int(raw[4:6])
    candidates: list[date] = []

    for century in (1900, 2000):
        try:
            candidate = date(century + year_part, month, day)
        except ValueError:
            continue
        age = reference_date.year - candidate.year
        if (reference_date.month, reference_date.day) < (
            candidate.month,
            candidate.day,
        ):
            age -= 1
        if 0 <= age <= max_age_years:
            candidates.append(candidate)

    if not candidates:
        raise MRZError(
            "The date of birth is invalid or outside the configured age range; "
            "verify it against the passport."
        )
    if len(candidates) > 1:
        raise MRZError(
            "The date-of-birth century is ambiguous; manual verification is required."
        )
    return candidates[0]


def _shift_year(value: date, years: int) -> date:
    target_year = value.year + years
    try:
        return value.replace(year=target_year)
    except ValueError:
        return value.replace(year=target_year, day=28)


def _expiry_date(
    raw: str,
    reference_date: date,
    max_past_years: int = 30,
    max_future_years: int = 20,
) -> date:
    """Resolve YYMMDD using a bounded validity window, refusing ambiguity."""
    if len(raw) != 6 or not raw.isdigit():
        raise MRZError("The date-of-expiry field must contain six digits.")

    year_part = int(raw[:2])
    month = int(raw[2:4])
    day = int(raw[4:6])
    earliest = _shift_year(reference_date, -max_past_years)
    latest = _shift_year(reference_date, max_future_years)
    candidates: list[date] = []

    for century in (1900, 2000, 2100):
        try:
            candidate = date(century + year_part, month, day)
        except ValueError:
            continue
        if earliest <= candidate <= latest:
            candidates.append(candidate)

    if not candidates:
        raise MRZError(
            "The date of expiry is outside the supported date window; "
            "verify the passport and reference date."
        )
    if len(candidates) > 1:
        raise MRZError(
            "The date-of-expiry century is ambiguous; manual verification is required."
        )
    return candidates[0]


def parse_td3(
    line1: str,
    line2: str,
    reference_date: date | None = None,
) -> PassportData:
    """Validate and parse a standard two-line, 44-character TD3 MRZ.

    The century of YYMMDD values is not encoded in a TD3 MRZ. This parser
    resolves dates only within documented plausibility windows and raises
    MRZError instead of silently guessing when the century is ambiguous.
    """
    reference_date = reference_date or date.today()
    first = _normalize_line(line1, 1)
    second = _normalize_line(line2, 2)

    if first[:2] != "P<":
        raise MRZError("The first TD3 line must begin with P<.")
    issuer = first[2:5]
    if not issuer.isalpha():
        raise MRZError("The issuing-state code is invalid.")

    raw_document_number = second[0:9]
    _validate_check_digit(
        raw_document_number,
        second[9],
        "passport-number",
    )
    document_number = raw_document_number.replace("<", "").strip()
    if not document_number:
        raise MRZError("The passport-number field is empty.")

    nationality = second[10:13]
    if not nationality.isalpha():
        raise MRZError("The nationality code is invalid.")

    raw_birth = second[13:19]
    _validate_check_digit(raw_birth, second[19], "date-of-birth")
    raw_expiry = second[21:27]
    _validate_check_digit(raw_expiry, second[27], "date-of-expiry")

    optional_data = second[28:42]
    optional_check = second[42]
    if optional_data.strip("<"):
        _validate_check_digit(optional_data, optional_check, "optional-data")
    elif optional_check not in {"<", "0"}:
        raise MRZError("The empty optional-data field has an invalid check digit.")

    composite_value = second[0:10] + second[13:20] + second[21:43]
    _validate_check_digit(composite_value, second[43], "composite")

    sex = second[20]
    if sex not in {"M", "F", "<"}:
        raise MRZError("The sex field contains an unsupported value.")

    name_field = first[5:44]
    if "<<" in name_field:
        surname_part, given_part = name_field.split("<<", 1)
    else:
        surname_part, given_part = name_field, ""
    surname = " ".join(part for part in surname_part.split("<") if part)
    given_names = " ".join(part for part in given_part.split("<") if part)
    if not surname:
        raise MRZError("The surname is missing from the MRZ.")

    return PassportData(
        document_number=document_number,
        issuer=issuer,
        nationality=nationality,
        date_of_birth=_birth_date(raw_birth, reference_date),
        sex=sex,
        date_of_expiry=_expiry_date(raw_expiry, reference_date),
        surname=surname,
        given_names=given_names,
        optional_data=optional_data,
    )
