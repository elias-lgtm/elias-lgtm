from pathlib import Path

import pytest
from docx import Document
from PIL import Image

from hireflow.template import TemplateError, fill_cv_template


def _make_template(path: Path) -> None:
    document = Document()

    paragraph = document.add_paragraph("Applicant: ")
    first = paragraph.add_run("{{FULL_")
    first.bold = True
    paragraph.add_run("NAME}}")

    document.add_paragraph("Passport: {{PASSPORT_NUMBER}}")
    document.add_paragraph("Date of birth: {{DATE_OF_BIRTH}}")
    document.add_paragraph("Age: {{AGE}}")
    document.add_paragraph("Expiry: {{DATE_OF_EXPIRY}}")
    document.add_paragraph("Nationality: {{NATIONALITY}}")
    document.add_paragraph("Sex: {{SEX}}")
    document.add_paragraph("Issue date: {{DATE_OF_ISSUE}}")
    document.add_paragraph("Birth place: {{PLACE_OF_BIRTH}}")
    document.add_paragraph("{{PASSPORT_PHOTO}}")

    table = document.add_table(rows=1, cols=1)
    table.cell(0, 0).text = "Applicant passport {{PASSPORT_NUMBER}}"
    document.sections[0].header.paragraphs[0].text = "Candidate {{FULL_NAME}}"
    document.save(path)


def _values():
    return {
        "FULL_NAME": "ANNA MARIA ERIKSSON",
        "PASSPORT_NUMBER": "L898902C3",
        "DATE_OF_BIRTH": "12 Aug 1974",
        "AGE": "51",
        "DATE_OF_EXPIRY": "15 Apr 2012",
        "NATIONALITY": "UTO",
        "SEX": "F",
        "DATE_OF_ISSUE": "[VERIFY MANUALLY]",
        "PLACE_OF_BIRTH": "[VERIFY MANUALLY]",
    }


def test_replaces_split_runs_and_places_photo(tmp_path):
    template = tmp_path / "template.docx"
    photo = tmp_path / "passport.png"
    output = tmp_path / "output" / "applicant.docx"
    _make_template(template)
    Image.new("RGB", (80, 100), "white").save(photo)

    result = fill_cv_template(template, photo, output, _values())

    generated = Document(result)
    body_text = "\n".join(paragraph.text for paragraph in generated.paragraphs)
    assert "Applicant: ANNA MARIA ERIKSSON" in body_text
    assert "Passport: L898902C3" in body_text
    assert "{{FULL_NAME}}" not in body_text
    assert "{{PASSPORT_PHOTO}}" not in body_text
    assert len(generated.inline_shapes) == 1
    assert "Candidate ANNA MARIA ERIKSSON" in generated.sections[0].header.paragraphs[0].text
    assert "L898902C3" in generated.tables[0].cell(0, 0).text


def test_refuses_to_overwrite_by_default(tmp_path):
    template = tmp_path / "template.docx"
    photo = tmp_path / "passport.png"
    output = tmp_path / "applicant.docx"
    _make_template(template)
    Image.new("RGB", (40, 50), "white").save(photo)
    output.write_text("existing")

    with pytest.raises(FileExistsError):
        fill_cv_template(template, photo, output, _values())


def test_requires_photo_placeholder(tmp_path):
    template = tmp_path / "no-photo.docx"
    photo = tmp_path / "passport.png"
    document = Document()
    for token in (
        "{{FULL_NAME}}",
        "{{PASSPORT_NUMBER}}",
        "{{DATE_OF_BIRTH}}",
        "{{AGE}}",
        "{{DATE_OF_EXPIRY}}",
        "{{NATIONALITY}}",
    ):
        document.add_paragraph(token)
    document.save(template)
    Image.new("RGB", (40, 50), "white").save(photo)

    with pytest.raises(TemplateError, match="exactly one"):
        fill_cv_template(template, photo, tmp_path / "out.docx", _values())
