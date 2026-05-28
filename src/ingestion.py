import os
os.environ.pop("DOCLING_ARTIFACTS_PATH", None)
from typing import Dict, Any

from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

from src.logger import logger


class DocumentIngestor:
    def __init__(self):
        # Desabilita OCR para evitar download de modelos pesados e erros de permissão no Streamlit Cloud
        pipeline_options = PdfPipelineOptions()
        pipeline_options.do_ocr = False

        self.converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options)
            }
        )
        self.log = logger.getChild("DocumentIngestor")
        self.log.info("DocumentIngestor initialized with OCR disabled")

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
