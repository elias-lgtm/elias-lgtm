"""Utilities for validating and parsing ICAO TD3 passport MRZ data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


class MRZError(ValueError):
    """Raised when a passport MRZ is malformed or fails validation."""


@dataclass(frozen=True)
class PassportData:
    surname: str
    given_names: str
    passport_number: str
    nationality: str
    date_of_birth: date
    expiry_date: date


_WEIGHTS = (7, 3, 1)


def _value(char: str) -> int:
    if char == "<":
        return 0
    if char.isdigit():
        return int(char)
    if "A" <= char <= "Z":
        return ord(char) - ord("A") + 10
    raise MRZError(f"Invalid MRZ character: {char!r}")


def _check_digit(data: str) -> str:
    total = sum(_value(char) * _WEIGHTS[i % 3] for i, char in enumerate(data))
    return str(total % 10)


def _validate_check(data: str, supplied: str, field: str) -> None:
    if not supplied.isdigit() or _check_digit(data) != supplied:
        raise MRZError(f"Invalid {field} check digit")


def _parse_mrz_date(raw: str, reference_year: int, *, birth: bool) -> date:
    if len(raw) != 6 or not raw.isdigit():
        raise MRZError("Invalid MRZ date")

    yy, month, day = int(raw[:2]), int(raw[2:4]), int(raw[4:6])
    century = reference_year // 100
    candidate = century * 100 + yy

    # Resolve the two-digit year relative to a configurable reference year.
    # For DOB, future dates are moved to the previous century.
    # For expiry, dates far in the past are moved to the next century.
    try:
        parsed = date(candidate, month, day)
    except ValueError as exc:
        raise MRZError("Invalid calendar date in MRZ") from exc

    if birth and parsed > date(reference_year, 12, 31):
        parsed = date(candidate - 100, month, day)
    elif not birth and parsed < date(reference_year - 10, 1, 1):
        parsed = date(candidate + 100, month, day)
    return parsed


def parse_td3(lines: list[str], *, reference_year: int | None = None) -> PassportData:
    """Parse and validate the two 44-character lines of an ICAO TD3 MRZ."""
    if len(lines) != 2:
        raise MRZError("A TD3 passport MRZ must contain exactly two lines")

    line1, line2 = (line.strip().upper() for line in lines)
    if len(line1) != 44 or len(line2) != 44:
        raise MRZError("Each TD3 MRZ line must contain exactly 44 characters")
    if not line1.startswith("P<"):
        raise MRZError("MRZ does not have a passport document code")
    if any(not (char.isdigit() or "A" <= char <= "Z" or char == "<") for char in line1 + line2):
        raise MRZError("MRZ contains unsupported characters")

    _validate_check(line2[0:9], line2[9], "passport number")
    _validate_check(line2[13:19], line2[19], "date of birth")
    _validate_check(line2[21:27], line2[27], "expiry date")
    _validate_check(line2[0:10] + line2[13:20] + line2[21:43], line2[43], "composite")

    name_field = line1[5:44].split("<<", 1)
    surname = name_field[0].replace("<", " ").strip()
    given_names = name_field[1].replace("<", " ").strip() if len(name_field) > 1 else ""
    year = reference_year or date.today().year

    return PassportData(
        surname=surname,
        given_names=given_names,
        passport_number=line2[0:9].replace("<", ""),
        nationality=line2[10:13],
        date_of_birth=_parse_mrz_date(line2[13:19], year, birth=True),
        expiry_date=_parse_mrz_date(line2[21:27], year, birth=False),
    )
