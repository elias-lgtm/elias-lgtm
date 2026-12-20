"""Local passport-image preprocessing and MRZ candidate recognition."""

from __future__ import annotations

import os
import re
from pathlib import Path

import cv2
import pytesseract


class OCRRecognitionError(RuntimeError):
    """Raised when an image cannot be read or an unambiguous MRZ is not found."""


_ALLOWED = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<")


def find_mrz_pair(text: str) -> tuple[str, str]:
    """Find one adjacent, exact-length TD3 pair in OCR text."""
    candidates: list[str] = []
    for raw_line in text.splitlines():
        candidate = re.sub(r"\s+", "", raw_line).upper()
        if len(candidate) == 44 and not (set(candidate) - _ALLOWED):
            candidates.append(candidate)

    pairs = {
        (candidates[index], candidates[index + 1])
        for index in range(len(candidates) - 1)
        if candidates[index].startswith("P<")
    }
    if not pairs:
        raise OCRRecognitionError(
            "No complete 44-character passport MRZ pair was recognized. "
            "Use a sharp, well-lit image showing both MRZ lines."
        )
    if len(pairs) > 1:
        raise OCRRecognitionError(
            "More than one possible passport MRZ pair was found; "
            "use a single-passport image."
        )
    return next(iter(pairs))


def _preprocessed_images(image):
    """Yield original and thresholded full-image/lower-band OCR candidates."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, _ = gray.shape
    lower_band = gray[int(height * 0.42) :, :]

    for region in (gray, lower_band):
        if region.size == 0:
            continue
        enlarged = cv2.resize(
            region,
            None,
            fx=2.0,
            fy=2.0,
            interpolation=cv2.INTER_CUBIC,
        )
        yield enlarged

        blurred = cv2.GaussianBlur(enlarged, (3, 3), 0)
        _, otsu = cv2.threshold(
            blurred,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )
        yield otsu

        adaptive = cv2.adaptiveThreshold(
            enlarged,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )
        yield adaptive


def extract_mrz(
    image_path: str | Path,
    tesseract_cmd: str | Path | None = None,
) -> tuple[str, str]:
    """Run local OCR over several image variants and return one clear TD3 pair."""
    path = Path(image_path)
    if not path.is_file():
        raise FileNotFoundError(f"Passport image not found: {path}")

    configured_command = tesseract_cmd or os.environ.get("TESSERACT_CMD")
    if configured_command:
        pytesseract.pytesseract.tesseract_cmd = str(configured_command)

    image = cv2.imread(str(path))
    if image is None:
        raise OCRRecognitionError(
            "The passport image could not be opened. Use a supported JPG or PNG file."
        )

    recognized_pairs: set[tuple[str, str]] = set()
    try:
        variants = list(_preprocessed_images(image))
        for variant in variants:
            for page_mode in (6, 11, 13):
                config = (
                    f"--oem 3 --psm {page_mode} "
                    "-c tessedit_char_whitelist="
                    "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789<"
                )
                text = pytesseract.image_to_string(variant, config=config)
                try:
                    recognized_pairs.add(find_mrz_pair(text))
                except OCRRecognitionError:
                    continue
    except pytesseract.pytesseract.TesseractNotFoundError as exc:
        raise OCRRecognitionError(
            "Tesseract OCR was not found. Install Tesseract or set TESSERACT_CMD."
        ) from exc
    except pytesseract.pytesseract.TesseractError as exc:
        raise OCRRecognitionError(f"Tesseract OCR failed: {exc}") from exc

    if not recognized_pairs:
        raise OCRRecognitionError(
            "OCR could not recognize both MRZ lines reliably. "
            "Retake the image without glare, blur, or cropping."
        )
    if len(recognized_pairs) > 1:
        raise OCRRecognitionError(
            "OCR produced conflicting MRZ readings. Manual review is required; "
            "no CV was generated."
        )
    return next(iter(recognized_pairs))
