"""Command-line interface for HireFlow."""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import date
from pathlib import Path

from hireflow.mrz import MRZError, parse_td3
from hireflow.ocr import OCRRecognitionError, extract_mrz
from hireflow.template import TemplateError, calculate_age, fill_cv_template


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png"}


def _date_value(value: str | None) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "Dates must use ISO format YYYY-MM-DD."
        ) from exc


def _format_date(value: date) -> str:
    return value.strftime("%d %b %Y")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hireflow",
        description=(
            "Extract and validate passport MRZ data locally, then populate "
            "a Word CV template."
        ),
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument(
        "--passport",
        type=Path,
        help="Path to one passport image (JPG or PNG).",
    )
    source.add_argument(
        "--input-dir",
        type=Path,
        help="Process all JPG and PNG passport images in a folder.",
    )
    parser.add_argument(
        "--template",
        type=Path,
        required=True,
        help="Word CV template containing the documented placeholders.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("output"),
        help="Directory for generated CVs and the batch report (default: output).",
    )
    parser.add_argument(
        "--tesseract",
        type=str,
        default=None,
        help="Tesseract executable path; TESSERACT_CMD is also supported.",
    )
    parser.add_argument(
        "--date-of-issue",
        type=_date_value,
        default=None,
        help="Verified date of issue, in YYYY-MM-DD format.",
    )
    parser.add_argument(
        "--place-of-birth",
        type=str,
        default=None,
        help="Verified place of birth; never inferred by OCR.",
    )
    parser.add_argument(
        "--as-of",
        type=_date_value,
        default=None,
        help="Date used for age and MRZ century interpretation (default: today).",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow existing output files to be replaced.",
    )
    return parser


def _applicant_values(passport_data, reference_date: date, issue_date, birth_place):
    return {
        "FULL_NAME": passport_data.full_name,
        "PASSPORT_NUMBER": passport_data.document_number,
        "DATE_OF_BIRTH": _format_date(passport_data.date_of_birth),
        "AGE": str(calculate_age(passport_data.date_of_birth, reference_date)),
        "DATE_OF_EXPIRY": _format_date(passport_data.date_of_expiry),
        "NATIONALITY": passport_data.nationality,
        "SEX": passport_data.sex,
        "DATE_OF_ISSUE": (
            _format_date(issue_date) if issue_date else "[VERIFY MANUALLY]"
        ),
        "PLACE_OF_BIRTH": birth_place or "[VERIFY MANUALLY]",
    }


def _process_one(
    image_path: Path,
    template_path: Path,
    output_path: Path,
    *,
    tesseract_cmd: str | None,
    reference_date: date,
    issue_date: date | None,
    birth_place: str | None,
    overwrite: bool,
) -> Path:
    line1, line2 = extract_mrz(image_path, tesseract_cmd=tesseract_cmd)
    passport_data = parse_td3(line1, line2, reference_date=reference_date)
    values = _applicant_values(
        passport_data,
        reference_date,
        issue_date,
        birth_place,
    )
    return fill_cv_template(
        template_path,
        image_path,
        output_path,
        values,
        overwrite=overwrite,
    )


def _write_report(output_dir: Path, rows: list[dict[str, str]]) -> Path:
    report_path = output_dir / "processing-report.csv"
    with report_path.open("w", newline="", encoding="utf-8") as report_file:
        writer = csv.DictWriter(
            report_file,
            fieldnames=("record_id", "status", "output_file", "message"),
        )
        writer.writeheader()
        writer.writerows(rows)
    return report_path


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.input_dir and (args.date_of_issue or args.place_of_birth):
        parser.error(
            "--date-of-issue and --place-of-birth are single-applicant fields; "
            "supply them separately when processing individual passports."
        )
    if args.input_dir and not args.input_dir.is_dir():
        parser.error(f"Input directory does not exist: {args.input_dir}")

    reference_date = args.as_of or date.today()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    if args.passport:
        if args.passport.suffix.lower() not in IMAGE_SUFFIXES:
            parser.error("Passport images must be JPG or PNG.")
        output_path = args.output_dir / "applicant_cv.docx"
        try:
            created = _process_one(
                args.passport,
                args.template,
                output_path,
                tesseract_cmd=args.tesseract,
                reference_date=reference_date,
                issue_date=args.date_of_issue,
                birth_place=args.place_of_birth,
                overwrite=args.overwrite,
            )
        except (
            FileNotFoundError,
            FileExistsError,
            PermissionError,
            ValueError,
            OCRRecognitionError,
            MRZError,
            TemplateError,
        ) as exc:
            print(f"Processing failed: {exc}", file=sys.stderr)
            return 1

        print(f"CV created: {created}")
        print("Review every populated field against the original passport before use.")
        return 0

    images = sorted(
        path
        for path in args.input_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )
    if not images:
        parser.error("The input directory contains no JPG or PNG passport images.")

    report_rows: list[dict[str, str]] = []
    success_count = 0
    for index, image_path in enumerate(images, start=1):
        record_id = f"applicant_{index:03d}"
        output_path = args.output_dir / f"{record_id}_cv.docx"
        try:
            created = _process_one(
                image_path,
                args.template,
                output_path,
                tesseract_cmd=args.tesseract,
                reference_date=reference_date,
                issue_date=None,
                birth_place=None,
                overwrite=args.overwrite,
            )
            report_rows.append(
                {
                    "record_id": record_id,
                    "status": "success",
                    "output_file": created.name,
                    "message": "Review required before release",
                }
            )
            success_count += 1
            print(f"{record_id}: CV created.")
        except (
            FileNotFoundError,
            FileExistsError,
            PermissionError,
            ValueError,
            OCRRecognitionError,
            MRZError,
            TemplateError,
        ) as exc:
            report_rows.append(
                {
                    "record_id": record_id,
                    "status": "failed",
                    "output_file": "",
                    "message": type(exc).__name__,
                }
            )
            print(f"{record_id}: processing failed ({type(exc).__name__}).")

    report_path = _write_report(args.output_dir, report_rows)
    print(
        f"Batch finished: {success_count}/{len(images)} CVs created. "
        f"Report: {report_path}"
    )
    print("Review every generated CV against its original passport.")
    return 0 if success_count == len(images) else 1


if __name__ == "__main__":
    raise SystemExit(main())
