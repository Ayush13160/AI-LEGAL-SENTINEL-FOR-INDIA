"""
File parser service — extracts text from PDF, DOCX, and TXT files.
"""

import io
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


async def parse_file(file_bytes: bytes, filename: str) -> str:
    """
    Parse uploaded file and extract text content.
    Supports PDF, DOCX, and TXT files.
    """
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        return _parse_pdf(file_bytes)
    elif suffix == ".docx":
        return _parse_docx(file_bytes)
    elif suffix in (".txt", ".text"):
        return _parse_txt(file_bytes)
    else:
        raise ValueError(f"Unsupported file type: {suffix}. Supported: .pdf, .docx, .txt")


def _parse_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF using pdfplumber."""
    try:
        import pdfplumber

        text_parts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)

        full_text = "\n\n".join(text_parts)

        if not full_text.strip():
            raise ValueError(
                "Could not extract text from PDF. "
                "The file may be scanned/image-based. Please upload a text-based PDF."
            )

        logger.info(f"Extracted {len(full_text)} chars from PDF ({len(text_parts)} pages)")
        return full_text

    except ImportError:
        raise RuntimeError("pdfplumber is not installed. Run: pip install pdfplumber")
    except Exception as e:
        if "Could not extract" in str(e) or "pdfplumber" in str(e):
            raise
        logger.error(f"Error parsing PDF: {e}")
        raise ValueError(f"Failed to parse PDF: {str(e)}")


def _parse_docx(file_bytes: bytes) -> str:
    """Extract text from DOCX using python-docx."""
    try:
        from docx import Document

        doc = Document(io.BytesIO(file_bytes))
        text_parts = []

        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)

        # Also extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    text_parts.append(row_text)

        full_text = "\n".join(text_parts)

        if not full_text.strip():
            raise ValueError("Could not extract text from DOCX. The file may be empty.")

        logger.info(f"Extracted {len(full_text)} chars from DOCX")
        return full_text

    except ImportError:
        raise RuntimeError("python-docx is not installed. Run: pip install python-docx")
    except Exception as e:
        if "Could not extract" in str(e) or "python-docx" in str(e):
            raise
        logger.error(f"Error parsing DOCX: {e}")
        raise ValueError(f"Failed to parse DOCX: {str(e)}")


def _parse_txt(file_bytes: bytes) -> str:
    """Extract text from plain text file."""
    try:
        text = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = file_bytes.decode("latin-1")
        except UnicodeDecodeError:
            raise ValueError("Could not decode text file. Please ensure it is UTF-8 encoded.")

    if not text.strip():
        raise ValueError("The text file is empty.")

    logger.info(f"Read {len(text)} chars from TXT")
    return text
