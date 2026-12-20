"""Command-line entry point for the employment document processor."""

from __future__ import annotations

import argparse
from pathlib import Path

from passport_cv.processor import fill_cv_template, passport_data_from_image


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract validated passport MRZ data and fill a CV template.")
    parser.add_argument("--image", required=True, type=Path, help="Passport image path")
    parser.add_argument("--template", required=True, type=Path, help="DOCX template path")
    parser.add_argument("--output", required=True, type=Path, help="Output DOCX path")
    parser.add_argument("--reference-year", type=int, help="Reference year for interpreting two-digit MRZ dates")
    args = parser.parse_args()

    try:
        data = passport_data_from_image(args.image, reference_year=args.reference_year)
        fill_cv_template(args.template, args.output, data)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Processing failed: {exc}\n")

    print(f"CV created: {args.output}")
    print("Review every extracted field against the original passport before use.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
