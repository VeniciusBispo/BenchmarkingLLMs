"""Page-by-page OCR with PaddleOCR as the primary engine and Tesseract fallback."""

import os
import shutil
import threading
from pathlib import Path
from typing import Any, List, Optional

import numpy as np
import pymupdf as fitz
from PIL import Image

from src.exceptions import ExtractionError
from src.logger import logger
from src.services.limpeza_sistema import limpar_paginas


def _tesseract_padrao_windows() -> Optional[str]:
    """Executável na pasta de instalação padrão, se não estiver no PATH."""
    if shutil.which("tesseract"):
        return None
    for base in (os.getenv("ProgramFiles"), os.getenv("ProgramFiles(x86)")):
        if base:
            candidato = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if candidato.is_file():
                return str(candidato)
    return None


class OCRService:
    """Extract native PDF text and OCR scanned pages without retaining page images."""

    SUPPORTED_ENGINES = {"paddle", "tesseract"}
    # Mesmos critérios do sistema de atas (services/pdf_service.py).
    DIGITAL_MIN_ALNUM_POR_PAGINA = 30
    RENDER_DPI = 200

    def __init__(self) -> None:
        self.log = logger.getChild("OCRService")
        self._paddle_engine: Optional[Any] = None
        self._paddle_lock = threading.Lock()
        self._recognition_lock = threading.Lock()

    def _get_paddle_engine(self) -> Any:
        if self._paddle_engine is None:
            with self._paddle_lock:
                if self._paddle_engine is None:
                    try:
                        # No Windows, o paddleocr importa o torch (via albumentations)
                        # depois de carregar o Paddle, e a DLL do torch falha nessa
                        # ordem (WinError 127 na primeira página). Importar antes evita.
                        import torch  # noqa: F401
                    except ImportError:
                        pass
                    from paddleocr import PaddleOCR

                    self._paddle_engine = PaddleOCR(
                        lang="pt",
                        use_angle_cls=True,
                        show_log=False,
                    )
        return self._paddle_engine

    def _paddle_text(self, image: Image.Image) -> str:
        with self._recognition_lock:
            image_array = np.ascontiguousarray(np.asarray(image)[:, :, ::-1])
            result = self._get_paddle_engine().ocr(image_array, cls=True)
        # Mesma leitura de backend/ocr.py do sistema.
        if not result or result[0] is None:
            return ""
        return "\n".join(
            "\n".join(linha[1][0] for linha in pagina) for pagina in result if pagina
        )

    @staticmethod
    def _tesseract_text(image: Image.Image) -> str:
        import pytesseract

        configured_command = os.getenv("TESSERACT_CMD") or _tesseract_padrao_windows()
        if configured_command:
            pytesseract.pytesseract.tesseract_cmd = configured_command
        tessdata_dir = os.getenv("TESSDATA_PREFIX")
        if not tessdata_dir:
            bundled_tessdata = Path(__file__).resolve().parents[2] / "tessdata"
            if bundled_tessdata.is_dir():
                tessdata_dir = str(bundled_tessdata)
        # Via ambiente: no Windows, aspas em --tessdata-dir viram parte do caminho.
        if tessdata_dir:
            os.environ["TESSDATA_PREFIX"] = tessdata_dir
        return pytesseract.image_to_string(image, lang="por").strip()

    def _recognize_page(
        self,
        image: Image.Image,
        page_number: int,
        engine: str = "paddle",
        allow_fallback: bool = True,
    ) -> str:
        if engine not in self.SUPPORTED_ENGINES:
            raise ValueError(f"Motor de OCR inválido: {engine}")

        if engine == "tesseract":
            try:
                text = self._tesseract_text(image)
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
                if not allow_fallback:
                    return ""  # como no sistema, página sem texto não é erro
                raise ExtractionError("PaddleOCR não reconheceu texto na página.")
            self.log.info(
                "Página reconhecida pelo PaddleOCR",
                extra={"page": page_number, "characters": len(text)},
            )
            return text
        except Exception as error:
            paddle_error_message = str(error)
            if not allow_fallback:
                # Na comparação entre motores, o Tesseract não pode responder
                # no lugar do PaddleOCR: a falha precisa aparecer no resultado.
                self.log.exception(
                    "PaddleOCR falhou e o fallback está desativado",
                    extra={"page": page_number, "error": paddle_error_message},
                )
                raise ExtractionError(
                    f"Falha do PaddleOCR na página {page_number}: {paddle_error_message}"
                ) from error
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

    def extract_pdf_text(
        self, file_path: str, engine: str = "paddle", allow_fallback: bool = True
    ) -> str:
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
                native_pages = 0
                ocr_pages = 0
                for page_index in range(len(document)):
                    page = document.load_page(page_index)
                    native_text = page.get_text()
                    alnum_count = sum(c.isalnum() for c in native_text)
                    if alnum_count > self.DIGITAL_MIN_ALNUM_POR_PAGINA:
                        page_texts.append(native_text)
                        native_pages += 1
                        del page
                        continue
                    pixmap = page.get_pixmap(dpi=self.RENDER_DPI)
                    image = Image.frombytes(
                        "RGB", (pixmap.width, pixmap.height), pixmap.samples
                    )
                    try:
                        page_texts.append(
                            self._recognize_page(
                                image, page_index + 1, engine, allow_fallback
                            )
                        )
                        ocr_pages += 1
                    finally:
                        image.close()
                        del pixmap
                        del page
                if ocr_pages == 0:
                    self.log.info(
                        "PDF digital: texto extraído diretamente",
                        extra={"file": path.name, "pages": native_pages, "engine": "native"},
                    )
                elif native_pages > 0:
                    self.log.info(
                        "PDF misto: texto nativo e OCR combinados por página",
                        extra={
                            "file": path.name,
                            "native_pages": native_pages,
                            "ocr_pages": ocr_pages,
                            "engine": engine,
                        },
                    )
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

        extracted_text = limpar_paginas(page_texts)
        if not extracted_text.strip():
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
