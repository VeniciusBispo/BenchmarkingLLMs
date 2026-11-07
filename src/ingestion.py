import os
os.environ.pop("DOCLING_ARTIFACTS_PATH", None)
from typing import Any, Dict

from src.logger import logger
from src.services.ocr import ocr_service


class DocumentIngestor:
    def __init__(self):
        self.log = logger.getChild("DocumentIngestor")
        self.log.info("DocumentIngestor initialized with PaddleOCR/Tesseract")

    def extract_text(
        self, file_path: str, ocr_engine: str = "paddle", allow_fallback: bool = True
    ) -> str:
        if not os.path.exists(file_path):
            self.log.error(f"File not found: {file_path}")
            raise FileNotFoundError(f"File not found: {file_path}")
        
        self.log.info(f"Extracting text from {file_path}")
        result = ocr_service.extract_pdf_text(
            file_path, engine=ocr_engine, allow_fallback=allow_fallback
        )
        self.log.info(f"Successfully extracted text from {file_path}")
        return result

    def process_ata(self, file_path: str) -> Dict[str, Any]:
        self.log.info(f"Processing ATA from {file_path}")
        markdown_content = self.extract_text(file_path)
        
        result = {
            "raw_content": markdown_content,
            "source": os.path.basename(file_path)
        }
        self.log.debug(f"ATA processed successfully", extra={"content_length": len(markdown_content)})
        return result


ingestor = DocumentIngestor()
