"""Page-by-page OCR with PaddleOCR as the primary engine and Tesseract fallback."""

import os
import threading
from pathlib import Path
from typing import Any, List, Optional

import numpy as np
import pymupdf as fitz
from PIL import Image

from src.exceptions import ExtractionError
from src.logger import logger


class OCRService:
    """Extract native PDF text and OCR scanned pages without retaining page images."""

    SUPPORTED_ENGINES = {"paddle", "tesseract"}
    NATIVE_TEXT_MIN_LENGTH = 20
    RENDER_SCALE = 2.0
    MIN_PADDLE_CONFIDENCE = 0.5

    def __init__(self) -> None:
        self.log = logger.getChild("OCRService")
        self._paddle_engine: Optional[Any] = None
        self._paddle_lock = threading.Lock()
        self._recognition_lock = threading.Lock()

    def _get_paddle_engine(self) -> Any:
        if self._paddle_engine is None:
            with self._paddle_lock:
                if self._paddle_engine is None:
                    from paddleocr import PaddleOCR

                    self._paddle_engine = PaddleOCR(
                        lang="pt",
                        use_angle_cls=True,
                        use_gpu=False,
                        show_log=False,
                    )
        return self._paddle_engine

    def _paddle_text(self, image: Image.Image) -> str:
        with self._recognition_lock:
            image_array = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
            result = self._get_paddle_engine().ocr(image_array, cls=True)
        if not result:
            return ""

        lines = result[0] if len(result) == 1 and isinstance(result[0], list) else result
        text_lines = []
        confidences = []
        for line in lines:
            if not isinstance(line, (list, tuple)) or len(line) < 2:
                continue
            recognition = line[1]
            if isinstance(recognition, (list, tuple)) and recognition:
                text = recognition[0]
                if isinstance(text, str) and text.strip():
                    text_lines.append(text.strip())
                    if len(recognition) > 1:
                        try:
                            confidences.append(float(recognition[1]))
                        except (TypeError, ValueError):
                            pass
        if confidences and sum(confidences) / len(confidences) < OCRService.MIN_PADDLE_CONFIDENCE:
            raise ExtractionError(
                "A confiança média do PaddleOCR ficou abaixo do limite aceito."
            )
        return "\n".join(text_lines)

    @staticmethod
    def _tesseract_text(image: Image.Image) -> str:
        import pytesseract

        configured_command = os.getenv("TESSERACT_CMD")
        if configured_command:
            pytesseract.pytesseract.tesseract_cmd = configured_command
        tessdata_dir = os.getenv("TESSDATA_PREFIX")
        if not tessdata_dir:
            bundled_tessdata = Path(__file__).resolve().parents[2] / "tessdata"
            if bundled_tessdata.is_dir():
                tessdata_dir = str(bundled_tessdata)
        config = f'--tessdata-dir "{tessdata_dir}"' if tessdata_dir else ""
        return pytesseract.image_to_string(
            image, lang="por", config=config
        ).strip()

    def _recognize_page(
        self, image: Image.Image, page_number: int, engine: str = "paddle"
    ) -> str:
        if engine not in self.SUPPORTED_ENGINES:
            raise ValueError(f"Motor de OCR inválido: {engine}")

        if engine == "tesseract":
            try:
                text = self._tesseract_text(image)
                if not text.strip():
                    raise ExtractionError("Tesseract não reconheceu texto na página.")
                self.log.info(
                    "Página reconhecida pelo Tesseract",
                    extra={
                        "page": page_number,
                        "characters": len(text),
                        "selected_engine": engine,
                    },
                )
                return text
            except Exception as error:
                self.log.exception(
                    "Tesseract selecionado falhou ao reconhecer a página",
                    extra={"page": page_number, "error": str(error)},
                )
                raise ExtractionError(
                    f"Falha do Tesseract na página {page_number}: {error}"
                ) from error

        try:
            text = self._paddle_text(image)
            if not text.strip():
                raise ExtractionError("PaddleOCR não reconheceu texto na página.")
            self.log.info(
                "Página reconhecida pelo PaddleOCR",
                extra={"page": page_number, "characters": len(text)},
            )
            return text
        except Exception as error:
            paddle_error_message = str(error)
            self.log.warning(
                "PaddleOCR falhou; acionando fallback Tesseract",
                extra={"page": page_number, "error": paddle_error_message},
            )

        try:
            text = self._tesseract_text(image)
            if not text.strip():
                raise ExtractionError("Tesseract não reconheceu texto na página.")
            self.log.info(
                "Página reconhecida pelo Tesseract",
                extra={"page": page_number, "characters": len(text)},
            )
            return text
        except Exception as tesseract_error:
            self.log.exception(
                "Falha nos dois motores de OCR para uma página",
                extra={
                    "page": page_number,
                    "paddle_error": paddle_error_message,
                    "tesseract_error": str(tesseract_error),
                },
            )
            raise ExtractionError(
                f"Falha de OCR na página {page_number}: "
                f"PaddleOCR: {paddle_error_message}; Tesseract: {tesseract_error}"
            ) from tesseract_error

    def extract_pdf_text(self, file_path: str, engine: str = "paddle") -> str:
        if engine not in self.SUPPORTED_ENGINES:
            raise ValueError(
                f"Motor de OCR inválido: {engine}. "
                f"Opções: {', '.join(sorted(self.SUPPORTED_ENGINES))}."
            )
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"Arquivo não encontrado: {file_path}")

        page_texts: List[str] = []
        self.log.info(
            "Iniciando extração do PDF",
            extra={"file": path.name, "selected_engine": engine},
        )
        try:
            with fitz.open(path) as document:
                if document.needs_pass:
                    raise ExtractionError("O PDF está protegido por senha.")
                page_count = len(document)
                for page_index in range(page_count):
                    page = document.load_page(page_index)
                    native_text = page.get_text("text").strip()
                    if len(native_text) >= self.NATIVE_TEXT_MIN_LENGTH:
                        page_texts.append(native_text)
                        self.log.info(
                            "Texto nativo extraído da página",
                            extra={
                                "file": path.name,
                                "page": page_index + 1,
                                "characters": len(native_text),
                                "engine": "native",
                            },
                        )
                        continue

                    pixmap = page.get_pixmap(
                        matrix=fitz.Matrix(self.RENDER_SCALE, self.RENDER_SCALE),
                        alpha=False,
                    )
                    image = Image.frombytes(
                        "RGB", (pixmap.width, pixmap.height), pixmap.samples
                    )
                    try:
                        page_texts.append(
                            self._recognize_page(image, page_index + 1, engine)
                        )
                    finally:
                        image.close()
                        del pixmap
                        del page
        except ExtractionError:
            raise
        except Exception as error:
            self.log.exception(
                "Erro ao processar PDF",
                extra={"file": path.name, "error": str(error)},
            )
            raise ExtractionError(
                f"Não foi possível processar o PDF {path.name}: {error}"
            ) from error

        extracted_text = "\n\n".join(text for text in page_texts if text.strip())
        if not extracted_text:
            raise ExtractionError(f"Nenhum texto foi extraído do PDF {path.name}.")
        self.log.info(
            "Extração do PDF concluída",
            extra={
                "file": path.name,
                "pages": len(page_texts),
                "characters": len(extracted_text),
            },
        )
        return extracted_text


ocr_service = OCRService()
