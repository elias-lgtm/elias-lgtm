"""Formatting-conscious Word template population for applicant CVs."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Iterable

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches
from docx.table import Table
from docx.text.paragraph import Paragraph


class TemplateError(ValueError):
    """Raised when a Word template is missing or misuses a placeholder."""


PHOTO_TOKEN = "{{PASSPORT_PHOTO}}"
REQUIRED_TOKENS = (
    "{{FULL_NAME}}",
    "{{PASSPORT_NUMBER}}",
    "{{DATE_OF_BIRTH}}",
    "{{AGE}}",
    "{{DATE_OF_EXPIRY}}",
    "{{NATIONALITY}}",
)


def calculate_age(birth_date, reference_date) -> int:
    """Calculate age without assuming that every year has 365 days."""
    if birth_date > reference_date:
        raise ValueError("Date of birth cannot be in the future.")
    return (
        reference_date.year
        - birth_date.year
        - (
            (reference_date.month, reference_date.day)
            < (birth_date.month, birth_date.day)
        )
    )


def _table_paragraphs(table: Table) -> Iterable[Paragraph]:
    for row in table.rows:
        for cell in row.cells:
            yield from cell.paragraphs
            for nested_table in cell.tables:
                yield from _table_paragraphs(nested_table)


def iter_document_paragraphs(document) -> Iterable[Paragraph]:
    """Visit document body, tables, and section headers/footers."""
    for paragraph in document.paragraphs:
        yield paragraph
    for table in document.tables:
        yield from _table_paragraphs(table)

    for section in document.sections:
        for container in (
            section.header,
            section.footer,
            section.first_page_header,
            section.first_page_footer,
            section.even_page_header,
            section.even_page_footer,
        ):
            for paragraph in container.paragraphs:
                yield paragraph
            for table in container.tables:
                yield from _table_paragraphs(table)


def _replace_token_across_runs(paragraph: Paragraph, token: str, replacement: str) -> int:
    """Replace a token even when Word has split it over several formatted runs."""
    replaced = 0
    while True:
        runs = paragraph.runs
        full_text = "".join(run.text for run in runs)
        start = full_text.find(token)
        if start < 0:
            return replaced

        end = start + len(token)
        cursor = 0
        start_index = end_index = None
        start_offset = end_offset = 0

        for index, run in enumerate(runs):
            run_end = cursor + len(run.text)
            if start_index is None and cursor <= start < run_end:
                start_index = index
                start_offset = start - cursor
            if start_index is not None and cursor < end <= run_end:
                end_index = index
                end_offset = end - cursor
                break
            cursor = run_end

        if start_index is None or end_index is None:
            raise TemplateError(
                f"Could not safely replace placeholder {token}; "
                "rebuild that placeholder as ordinary paragraph text."
            )

        if start_index == end_index:
            original = runs[start_index].text
            runs[start_index].text = (
                original[:start_offset] + replacement + original[end_offset:]
            )
        else:
            first_text = runs[start_index].text
            last_text = runs[end_index].text
            runs[start_index].text = first_text[:start_offset] + replacement
            for index in range(start_index + 1, end_index):
                runs[index].text = ""
            runs[end_index].text = last_text[end_offset:]
        replaced += 1


def _insert_photo(paragraph: Paragraph, photo_path: Path, width_inches: float) -> None:
    if paragraph.text.strip() != PHOTO_TOKEN:
        raise TemplateError(
            "{{PASSPORT_PHOTO}} must be the only text in its own paragraph "
            "or table-cell paragraph."
        )
    for run in paragraph.runs:
        run.text = ""
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.add_run().add_picture(str(photo_path), width=Inches(width_inches))


def fill_cv_template(
    template_path: str | Path,
    photo_path: str | Path,
    output_path: str | Path,
    values: dict[str, str],
    *,
    photo_width_inches: float = 1.25,
    overwrite: bool = False,
) -> Path:
    """Fill a DOCX template and place the passport photo at its explicit token.

    Placeholder keys are names without braces, for example FULL_NAME.
    Required tokens and exactly one photo token must exist in the template.
    """
    template = Path(template_path)
    photo = Path(photo_path)
    output = Path(output_path)

    if not template.is_file():
        raise FileNotFoundError(f"Word template not found: {template}")
    if not photo.is_file():
        raise FileNotFoundError(f"Passport photo not found: {photo}")
    if output.exists() and not overwrite:
        raise FileExistsError(
            f"Output already exists: {output}. Use --overwrite to replace it."
        )
    if photo_width_inches <= 0:
        raise ValueError("Photo width must be greater than zero.")

    document = Document(str(template))
    paragraphs = list(iter_document_paragraphs(document))
    combined_text = "\n".join(paragraph.text for paragraph in paragraphs)

    missing = [token for token in REQUIRED_TOKENS if token not in combined_text]
    if missing:
        raise TemplateError(
            "The Word template is missing required placeholders: "
            + ", ".join(missing)
        )

    photo_paragraphs = [
        paragraph for paragraph in paragraphs if PHOTO_TOKEN in paragraph.text
    ]
    if len(photo_paragraphs) != 1:
        raise TemplateError(
            "The Word template must contain exactly one {{PASSPORT_PHOTO}} "
            "placeholder in the desired image position."
        )
    _insert_photo(photo_paragraphs[0], photo, photo_width_inches)

    replacements = {
        "{{" + key.strip("{} ") + "}}": str(value)
        for key, value in values.items()
    }
    for token, replacement in replacements.items():
        for paragraph in paragraphs:
            _replace_token_across_runs(paragraph, token, replacement)

    remaining = [
        token
        for paragraph in paragraphs
        for token in (
            "{{FULL_NAME}}",
            "{{PASSPORT_NUMBER}}",
            "{{DATE_OF_BIRTH}}",
            "{{AGE}}",
            "{{DATE_OF_EXPIRY}}",
            "{{NATIONALITY}}",
            "{{SEX}}",
            "{{DATE_OF_ISSUE}}",
            "{{PLACE_OF_BIRTH}}",
        )
        if token in paragraph.text
    ]
    if remaining:
        raise TemplateError(
            "Some template placeholders were not supplied: "
            + ", ".join(sorted(set(remaining)))
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            suffix=".docx",
            prefix=".hireflow-",
            dir=output.parent,
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
        document.save(str(temporary_path))
        if output.exists() and not overwrite:
            raise FileExistsError(
                f"Output already exists: {output}. Use --overwrite to replace it."
            )
        os.replace(temporary_path, output)
        temporary_path = None
    finally:
        if temporary_path and temporary_path.exists():
            temporary_path.unlink()

    return output
