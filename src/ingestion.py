import os
os.environ["DOCLING_ARTIFACTS_PATH"] = "/tmp/docling_models"

from docling.document_converter import DocumentConverter
from typing import Dict, Any

from src.logger import logger


class DocumentIngestor:
    def __init__(self):
        self.converter = DocumentConverter()
        self.log = logger.getChild("DocumentIngestor")
        self.log.info("DocumentIngestor initialized")

    def extract_text(self, file_path: str) -> str:
        if not os.path.exists(file_path):
            self.log.error(f"File not found: {file_path}")
            raise FileNotFoundError(f"File not found: {file_path}")
        
        self.log.info(f"Extracting text from {file_path}")
        result = self.converter.convert(file_path)
        self.log.info(f"Successfully extracted text from {file_path}")
        return result.document.export_to_markdown()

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
