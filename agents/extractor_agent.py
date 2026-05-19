import os
import pdfplumber
import easyocr
import torch

from config.logger import get_logger

logger = get_logger("Extractor")

try:
    from docling.document_converter import DocumentConverter
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False

try:
    import camelot
    CAMELOT_AVAILABLE = True
except ImportError:
    camelot = None
    CAMELOT_AVAILABLE = False

try:
    from docx import Document
    DOCX_AVAILABLE = True
except ImportError:
    Document = None
    DOCX_AVAILABLE = False


class ExtractorAgent:

    def __init__(self):
        if DOCLING_AVAILABLE:
            self.converter = DocumentConverter()
            logger.info("Docling available and initialized")
        else:
            self.converter = None
            logger.info("Docling not available, using fallback only")

        # Initialize EasyOCR reader for English
        self.ocr_reader = easyocr.Reader(['en'], gpu=torch.cuda.is_available())
        logger.info("EasyOCR reader initialized")

    def run(self, state: dict):
        file_path = state["file_path"]

        logger.info(f"Processing started | file={file_path}")

        docling_result = {"raw_text": "", "tables": []}
        fallback_result = {"raw_text": "", "tables": []}

        if DOCLING_AVAILABLE:
            try:
                logger.info("Docling extraction started")
                docling_result = self._extract_with_docling(file_path)
                logger.info("Docling extraction completed")
            except Exception as e:
                logger.warning(f"Docling failed: {e}")

        try:
            logger.info("Fallback extraction started")
            fallback_result = self._fallback_extract(file_path)
            logger.info("Fallback extraction completed")
        except Exception as e:
            logger.warning(f"Fallback failed: {e}")

        combined_text = (
            (docling_result.get("raw_text") or "") +
            "\n" +
            (fallback_result.get("raw_text") or "")
        ).strip()

        combined_tables = (
            (docling_result.get("tables") or []) +
            (fallback_result.get("tables") or [])
        )

        source_type = "fallback"
        if DOCLING_AVAILABLE:
            source_type = "docling+fallback"
        elif fallback_result.get("source_type"):
            source_type = fallback_result.get("source_type")

        logger.info(
            f"Extraction summary | text_len={len(combined_text)} tables={len(combined_tables)}"
        )

        state["extracted_data"] = {
            "text": combined_text,
            "tables": combined_tables,
            "source_type": source_type
        }

        state["raw_text"] = combined_text
        state["tables"] = combined_tables
        state["status"] = "extracted"

        logger.info("Processing completed")

        return state

    def _extract_with_docling(self, file_path):
        logger.info("Docling conversion started")

        result = self.converter.convert(file_path)

        text = result.document.export_to_text()

        tables = []
        if hasattr(result.document, "tables"):
            for table in result.document.tables:
                tables.append(str(table))

        logger.info(f"Docling extracted | text_len={len(text)} tables={len(tables)}")

        return {"raw_text": text, "tables": tables, "source_type": "docling"}

    def _fallback_extract(self, file_path):
        ext = os.path.splitext(file_path)[1].lower()

        logger.info(f"Fallback routing | type={ext}")

        if ext == ".pdf":
            return self._extract_pdf(file_path)
        elif ext == ".docx":
            return self._extract_docx(file_path)
        elif ext in [".png", ".jpg", ".jpeg"]:
            return self._extract_image(file_path)
        else:
            logger.error(f"Unsupported file type: {ext}")
            raise ValueError(f"Unsupported file type: {ext}")

    def _extract_pdf(self, file_path):
        logger.info("PDF extraction started")

        text = ""
        tables = []

        with pdfplumber.open(file_path) as pdf:
            logger.info(f"PDF pages detected: {len(pdf.pages)}")

            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"

                page_tables = page.extract_tables()
                if page_tables:
                    for table in page_tables:
                        tables.append(table)
                        for row in table:
                            row_text = " | ".join([str(cell) if cell else "" for cell in row])
                            text += row_text + "\n"

        if not CAMELOT_AVAILABLE:
            logger.warning("Camelot not available, skipping table extraction")
            return {
                "raw_text": text,
                "tables": tables,
                "source_type": "pdf_enhanced",
                "status": "fallback_used"
            }

        try:
            logger.info("Camelot extraction started")
            tables_camelot = camelot.read_pdf(file_path, pages="all")

            for t in tables_camelot:
                df = t.df
                table_data = df.values.tolist()
                tables.append(table_data)

                for row in table_data:
                    text += " | ".join(row) + "\n"

            logger.info(f"Camelot extracted tables: {len(tables_camelot)}")

        except Exception as e:
            logger.warning(f"Camelot failed: {e}")

        logger.info("PDF extraction completed")

        return {
            "raw_text": text,
            "tables": tables,
            "source_type": "pdf_enhanced",
            "status": "fallback_used"
        }

    def _extract_docx(self, file_path):
        logger.info("DOCX extraction started")

        if not DOCX_AVAILABLE:
            raise ImportError("python-docx is required to extract DOCX invoices")

        doc = Document(file_path)

        text = "\n".join([p.text for p in doc.paragraphs])

        tables = []
        for table in doc.tables:
            tables.append([[cell.text for cell in row.cells] for row in table.rows])

        logger.info(f"DOCX extracted | paragraphs={len(doc.paragraphs)} tables={len(tables)}")

        return {"raw_text": text, "tables": tables, "source_type": "docx"}

    def _extract_image(self, file_path):
        logger.info("Image OCR extraction started")

        try:
            # EasyOCR extraction
            results = self.ocr_reader.readtext(file_path, detail=0)
            text = " ".join(results)
            logger.info(f"OCR extracted text_len={len(text)}")

        except Exception as e:
            logger.error(f"OCR failed: {e}")
            text = ""

        return {
            "raw_text": text,
            "tables": [],
            "source_type": "image_fallback_enhanced",
            "status": "fallback_used"
        }
