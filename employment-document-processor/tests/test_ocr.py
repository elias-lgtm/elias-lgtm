import pytest

from hireflow.ocr import OCRRecognitionError, find_mrz_pair


LINE_1 = "P<UTOERIKSSON<<ANNA<MARIA<<<<<<<<<<<<<<<<<<<"
LINE_2 = "L898902C36UTO7408122F1204159ZE184226B<<<<<10"


def test_finds_adjacent_td3_lines():
    text = "Unrelated OCR text\n" + LINE_1 + "\n" + LINE_2 + "\nFooter"
    assert find_mrz_pair(text) == (LINE_1, LINE_2)


def test_rejects_incomplete_mrz():
    with pytest.raises(OCRRecognitionError, match="No complete"):
        find_mrz_pair(LINE_1 + "\n" + LINE_2[:-1])


def test_rejects_multiple_candidate_pairs():
    other_line = "X" * 44
    text = "\n".join((LINE_1, LINE_2, LINE_1, other_line))
    with pytest.raises(OCRRecognitionError, match="More than one"):
        find_mrz_pair(text)
