# HireFlow — Employment Document Automation

[![Tests](https://github.com/elias-lgtm/elias-lgtm/actions/workflows/employment-docs.yml/badge.svg)](https://github.com/elias-lgtm/elias-lgtm/actions/workflows/employment-docs.yml)

HireFlow is a local-first Python application that helps an employment-agency team turn passport images into draft applicant CVs using a Word template.

The project extends a workflow used in an employment-agency setting: reducing repetitive data entry and making applicant document preparation more consistent. The current codebase adds validation, safer file handling, automated tests, and batch processing.

## What it does

- Reads JPG and PNG passport images using OpenCV and local Tesseract OCR.
- Tries several image-preprocessing variants and OCR page-segmentation modes.
- Accepts only an exact two-line, 44-character TD3 MRZ candidate pair.
- Validates passport-number, date-of-birth, date-of-expiry, optional-data, and composite check digits.
- Resolves two-digit MRZ dates only within documented plausibility windows; ambiguous dates stop processing for manual review.
- Populates placeholders in a DOCX template, including placeholders split across Word text runs.
- Inserts the passport image at an explicit {{PASSPORT_PHOTO}} placeholder.
- Supports one-passport processing and folder-based batch processing.
- Produces a CSV batch summary without copying extracted passport details into the report.
- Keeps date of issue and place of birth as manual-review fields unless a verified value is supplied.

## Project structure

    employment-document-processor/
    ├── pyproject.toml
    ├── requirements.txt
    ├── README.md
    ├── src/
    │   └── hireflow/
    │       ├── __init__.py
    │       ├── __main__.py
    │       ├── cli.py
    │       ├── mrz.py
    │       ├── ocr.py
    │       └── template.py
    └── tests/
        ├── test_mrz.py
        ├── test_ocr.py
        └── test_template.py

## Requirements

- Python 3.10 or newer
- Tesseract OCR installed on the computer
- A passport image in JPG or PNG format
- A DOCX CV template containing the placeholders below

Install the project dependencies from this directory:

    python -m pip install -r requirements.txt -e .

On Windows, if Tesseract is not available on PATH, set its executable location:

    $env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"

The --tesseract command-line option can also be used to provide the executable path.

## Prepare the Word template

Add these placeholders to the DOCX template wherever the corresponding values should appear:

| Placeholder | Value |
|---|---|
| {{FULL_NAME}} | Given names and surname from the MRZ |
| {{PASSPORT_NUMBER}} | Validated passport number |
| {{DATE_OF_BIRTH}} | Parsed date of birth |
| {{AGE}} | Age calculated for the selected reference date |
| {{DATE_OF_EXPIRY}} | Parsed passport expiry date |
| {{NATIONALITY}} | MRZ nationality code |
| {{SEX}} | MRZ sex marker |
| {{DATE_OF_ISSUE}} | Manually verified date, or review marker |
| {{PLACE_OF_BIRTH}} | Manually verified birthplace, or review marker |
| {{PASSPORT_PHOTO}} | Passport photo insertion point |

The {{PASSPORT_PHOTO}} token must be the only text in its own paragraph (or table-cell paragraph). Place that paragraph exactly where the passport image should appear. HireFlow will not remove an arbitrary existing image.

The six core placeholders (name, passport number, date of birth, age, expiry date, and nationality) are required. The sex, issue-date, and birthplace fields are supported when included.

## Run it

Single passport:

    python -m hireflow --passport "input/passport.jpg" --template "templates/empty-cv.docx" --output-dir output

Windows example using an explicit Tesseract path:

    python -m hireflow --passport ".\input\passport.jpg" --template ".\templates\empty-cv.docx" --output-dir ".\output" --tesseract "C:\Program Files\Tesseract-OCR\tesseract.exe"

Supply verified optional fields for one applicant:

    python -m hireflow --passport input/passport.jpg --template templates/empty-cv.docx --date-of-issue 2022-04-15 --place-of-birth "Addis Ababa"

Batch process a folder:

    python -m hireflow --input-dir input/passports --template templates/empty-cv.docx --output-dir output

For reproducible age calculations and century interpretation, set an explicit reference date:

    python -m hireflow --passport input/passport.jpg --template templates/empty-cv.docx --as-of 2026-12-20

Use --overwrite only when you deliberately want to replace existing output files. Batch mode writes files such as applicant_001_cv.docx and a processing-report.csv file into the output directory.

## Run tests

    python -m pytest -q

The automated tests cover the sample TD3 MRZ and its check digits, malformed MRZ input, OCR line-pair detection, Word placeholder replacement across split runs, photo placement, and overwrite protection. GitHub Actions runs the test suite on relevant pushes and pull requests.

## Important limitations and safe use

- OCR is not guaranteed to read every passport image correctly. A generated CV is a draft and must be checked against the original passport by an authorized staff member.
- A TD3 MRZ stores dates as six digits without a century. HireFlow uses configurable plausibility windows and stops when the century cannot be resolved safely.
- Date of issue and place of birth are not reliably derivable from the TD3 MRZ. HireFlow does not invent them.
- OCR disagreement, invalid check digits, incomplete MRZ lines, and ambiguous dates stop document generation.
- The current implementation handles standard two-line TD3 passport MRZs. It does not support ID-card TD1/TD2 formats or visa MRZ formats.
- Processing is local. The software does not upload passport images or generated CVs to a remote service.
- Passport images and generated applicant documents are sensitive personal data. Obtain appropriate authorization, restrict access, encrypt storage where appropriate, and follow applicable privacy and retention requirements.

Do not commit real passport images, applicant information, generated CVs, or populated templates to GitHub.

## Engineering decisions

The original workflow used fixed desktop paths, selected OCR lines by position, guessed some fields, and modified the first embedded image in a Word file. HireFlow separates OCR, MRZ parsing, document creation, and the CLI; replaces guesses with manual review; uses explicit template placeholders; prevents accidental overwrite; and tests its core behaviors.

Batch processing, the command-line interface, strict validation, package structure, automated tests, documentation, and CI are the current expanded implementation. A graphical interface and a database-backed applicant registry are not included.
