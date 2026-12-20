"""OCR and DOCX template helpers for the employment document workflow."""

from __future__ import annotations

import os
from pathlib import Path

import cv2
import pytesseract
from docx import Document

from .mrz import PassportData, parse_td3


def configure_tesseract() -> None:
    executable = os.getenv("TESSERACT_CMD")
    if executable:
        pytesseract.pytesseract.tesseract_cmd = executable


def extract_mrz_lines(image_path: Path) -> list[str]:
    if not image_path.is_file():
        raise FileNotFoundError(f"Passport image not found: {image_path}")

    image = cv2.imread(str(image_path))
    if image is None:
        raise ValueError("The passport image could not be opened")

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]

    configure_tesseract()
    text = pytesseract.image_to_string(
        gray,
        config="--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<",
    )

    candidates = [
        "".join(line.split()).upper()
        for line in text.splitlines()
        if len("".join(line.split())) == 44
    ]
    for index in range(len(candidates) - 1):
        pair = candidates[index : index + 2]
        if pair[0].startswith("P<"):
            return pair
    raise ValueError("Could not identify two TD3 MRZ lines; check image quality or enter data manually")


def calculate_age(birth_date, today=None) -> int:
    from datetime import date

    current = today or date.today()
    return current.year - birth_date.year - (
        (current.month, current.day) < (birth_date.month, birth_date.day)
    )


def passport_data_from_image(image_path: Path, *, reference_year: int | None = None) -> PassportData:
    return parse_td3(extract_mrz_lines(image_path), reference_year=reference_year)


def _replace_in_paragraph(paragraph, replacements: dict[str, str]) -> None:
    # Preserve run formatting when each placeholder is contained in one run.
    for run in paragraph.runs:
        for placeholder, value in replacements.items():
            if placeholder in run.text:
                run.text = run.text.replace(placeholder, value)


def fill_cv_template(template_path: Path, output_path: Path, data: PassportData) -> None:
    if not template_path.is_file():
        raise FileNotFoundError(f"CV template not found: {template_path}")

    replacements = {
        "{{FULL_NAME}}": f"{data.given_names} {data.surname}".strip(),
        "{{PASSPORT_NUMBER}}": data.passport_number,
        "{{DATE_OF_BIRTH}}": data.date_of_birth.strftime("%d %b %Y").upper(),
        "{{AGE}}": str(calculate_age(data.date_of_birth)),
        "{{DATE_OF_EXPIRY}}": data.expiry_date.strftime("%d %b %Y").upper(),
        "{{NATIONALITY}}": data.nationality,
    }

    document = Document(template_path)
    for paragraph in document.paragraphs:
        _replace_in_paragraph(paragraph, replacements)
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    _replace_in_paragraph(paragraph, replacements)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    document.save(output_path)
