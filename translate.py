"""
Translation endpoint — translate text to Indian languages.
"""

import logging
from fastapi import APIRouter, HTTPException

from backend.models.schemas import TranslateRequest, TranslateResponse
from backend.services.translator import translate_text

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["translate"])

SUPPORTED_LANGUAGES = {"en", "hi", "ta", "te", "mr", "bn", "gu", "kn"}


@router.post("/translate", response_model=TranslateResponse)
async def translate(request: TranslateRequest):
    """
    Translate text to an Indian language using Ollama Mistral.
    """
    if not request.text or not request.text.strip():
        raise HTTPException(status_code=400, detail="Text cannot be empty")

    if request.target_language not in SUPPORTED_LANGUAGES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported language: {request.target_language}. "
                   f"Supported: {', '.join(sorted(SUPPORTED_LANGUAGES))}"
        )

    # If same language, return as-is
    if request.target_language == request.source_language:
        return TranslateResponse(
            translated_text=request.text,
            target_language=request.target_language,
        )

    try:
        translated = await translate_text(
            text=request.text,
            target_language=request.target_language,
            source_language=request.source_language,
        )
        return TranslateResponse(
            translated_text=translated,
            target_language=request.target_language,
        )
    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.error(f"Translation endpoint error: {e}")
        raise HTTPException(status_code=500, detail=f"Translation failed: {str(e)}")
