"""
Contract upload and analysis endpoints.
"""

import logging
import traceback
from fastapi import APIRouter, UploadFile, File, HTTPException

from backend.models.schemas import UploadResponse, AnalyzeRequest, AnalysisResult
from backend.services.file_parser import parse_file
from backend.services.analyzer import analyze_contract

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["analyze"])

# In-memory store for the last uploaded contract (simple single-user demo)
_last_contract_text: str = ""


def get_last_contract() -> str:
    """Get the last uploaded contract text (for chatbot context)."""
    return _last_contract_text


@router.post("/upload", response_model=UploadResponse)
async def upload_contract(file: UploadFile = File(...)):
    """
    Upload a contract file (PDF, DOCX, or TXT).
    Extracts text and returns it for analysis.
    """
    global _last_contract_text

    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    # Validate file type
    allowed_extensions = (".pdf", ".docx", ".txt", ".text")
    filename_lower = file.filename.lower()
    if not any(filename_lower.endswith(ext) for ext in allowed_extensions):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(allowed_extensions)}"
        )

    # Validate file size (max 10MB)
    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 10MB.")

    try:
        extracted_text = await parse_file(contents, file.filename)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))

    _last_contract_text = extracted_text

    return UploadResponse(
        filename=file.filename,
        file_type=file.filename.rsplit(".", 1)[-1].upper(),
        char_count=len(extracted_text),
        preview=extracted_text[:500],
        full_text=extracted_text,
    )


@router.post("/analyze", response_model=AnalysisResult)
async def analyze(request: AnalyzeRequest):
    """
    Run full AI analysis on contract text.
    Returns risk score, detected clauses, and summary.
    """
    global _last_contract_text

    if not request.contract_text or len(request.contract_text.strip()) < 50:
        raise HTTPException(
            status_code=400,
            detail="Contract text is too short. Please provide a valid contract."
        )

    # Store for chatbot context
    _last_contract_text = request.contract_text

    try:
        result = await analyze_contract(request.contract_text, request.output_language)
        return result
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except TimeoutError as e:
        raise HTTPException(status_code=504, detail=str(e))
    except Exception as e:
        logger.error(f"Analysis endpoint error: {e}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")
