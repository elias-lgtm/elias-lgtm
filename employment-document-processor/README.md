# Employment Document Processor

[![Tests](https://github.com/elias-lgtm/elias-lgtm/actions/workflows/employment-docs.yml/badge.svg)](https://github.com/elias-lgtm/elias-lgtm/actions/workflows/employment-docs.yml)

A Python tool for extracting passport MRZ data with OCR and preparing applicant CV documents from a Word template.

This project is an extension of a workflow developed to reduce repetitive applicant-data entry in an employment-agency setting.

## Current scope

- Read passport images with Tesseract OCR.
- Preprocess images before OCR.
- Identify and validate ICAO TD3 passport MRZ lines and their check digits.
- Extract passport number, date of birth, expiry date, nationality, and name.
- Calculate age using a configurable date pivot.
- Populate a DOCX template using explicit placeholders.
- Keep date of issue and place of birth as manual-review fields unless reliable source data is supplied.
- Never include passport images or applicant records in the repository.

## Why these safeguards matter

Passport data is sensitive. Use this tool only with appropriate authorization, store applicant files securely, and do not upload real passports, generated CVs, or personal records to GitHub. OCR output must be reviewed by an authorized person before a CV is finalized.

## Requirements

- Python 3.10+
- Tesseract OCR installed locally
- Dependencies in `requirements.txt`

Install Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Set the Tesseract executable path through the `TESSERACT_CMD` environment variable if it is not available on PATH.

## Template placeholders

Create a Word template containing placeholders such as:

- `{{FULL_NAME}}`
- `{{PASSPORT_NUMBER}}`
- `{{DATE_OF_BIRTH}}`
- `{{AGE}}`
- `{{DATE_OF_EXPIRY}}`
- `{{NATIONALITY}}`

The date of issue and place of birth should be entered only after manual verification.

## Status

Initial refactor: MRZ parsing, check-digit validation, configurable date interpretation, and safe template filling. Batch processing and a user interface are planned extensions, not existing features.
