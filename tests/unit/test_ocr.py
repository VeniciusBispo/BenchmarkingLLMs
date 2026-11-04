from unittest.mock import patch

import pytest
from PIL import Image

from src.exceptions import ExtractionError
from src.services.ocr import OCRService


@pytest.fixture
def ocr_page():
    image = Image.new("RGB", (8, 8))
    yield image
    image.close()


def test_paddleocr_is_primary_engine(ocr_page):
    service = OCRService()
    with patch.object(service, "_paddle_text", return_value="Texto Paddle") as paddle:
        with patch.object(service, "_tesseract_text") as tesseract:
            assert service._recognize_page(ocr_page, 1) == "Texto Paddle"

    paddle.assert_called_once_with(ocr_page)
    tesseract.assert_not_called()


def test_tesseract_selection_skips_paddle(ocr_page):
    service = OCRService()
    with patch.object(service, "_paddle_text") as paddle:
        with patch.object(service, "_tesseract_text", return_value="Texto Tesseract"):
            assert service._recognize_page(
                ocr_page, 1, engine="tesseract"
            ) == "Texto Tesseract"

    paddle.assert_not_called()


def test_invalid_engine_is_rejected_before_opening_pdf():
    service = OCRService()
    with pytest.raises(ValueError, match="Motor de OCR inválido"):
        service.extract_pdf_text("not-opened.pdf", engine="unknown")


def test_tesseract_is_used_when_paddle_raises(ocr_page):
    service = OCRService()
    with patch.object(
        service, "_paddle_text", side_effect=RuntimeError("Paddle indisponível")
    ):
        with patch.object(
            service, "_tesseract_text", return_value="Texto Tesseract"
        ) as tesseract:
            assert service._recognize_page(ocr_page, 3) == "Texto Tesseract"

    tesseract.assert_called_once_with(ocr_page)


def test_tesseract_is_used_when_paddle_returns_empty(ocr_page):
    service = OCRService()
    with patch.object(service, "_paddle_text", return_value=""):
        with patch.object(
            service, "_tesseract_text", return_value="Texto Tesseract"
        ) as tesseract:
            assert service._recognize_page(ocr_page, 3) == "Texto Tesseract"

    tesseract.assert_called_once_with(ocr_page)


def test_tesseract_is_used_when_paddle_confidence_is_low(ocr_page):
    service = OCRService()
    with patch.object(service, "_get_paddle_engine") as paddle_engine:
        paddle_engine.return_value.ocr.return_value = [
            [[(0, 0), ("Texto incerto", 0.2)]]
        ]
        with patch.object(
            service, "_tesseract_text", return_value="Texto revisado"
        ) as tesseract:
            assert service._recognize_page(ocr_page, 4) == "Texto revisado"

    tesseract.assert_called_once_with(ocr_page)


def test_both_ocr_errors_include_page_number(ocr_page):
    service = OCRService()
    with patch.object(service, "_paddle_text", side_effect=RuntimeError("Paddle falhou")):
        with patch.object(
            service, "_tesseract_text", side_effect=RuntimeError("Tesseract falhou")
        ):
            with pytest.raises(ExtractionError, match="página 2"):
                service._recognize_page(ocr_page, 2)
