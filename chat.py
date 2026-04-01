"""
Legal chatbot endpoint.
Maintains conversation context and optionally uses uploaded contract as context.
"""

import logging
from fastapi import APIRouter, HTTPException

from backend.models.schemas import ChatRequest, ChatResponse
from backend.services.ollama_client import chat_completion_with_history
from backend.prompts.templates import (
    CHATBOT_SYSTEM,
    CHATBOT_USER,
    CHATBOT_USER_WITH_CONTEXT,
    get_language_name,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Legal chatbot — answers questions about Indian freelancer contract law.
    Supports conversation history and contract context.
    """
    if not request.message or not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    language_name = get_language_name(request.language)

    # Get contract context if available
    from backend.routers.analyze import get_last_contract
    contract_context = get_last_contract()

    # Build user prompt
    if contract_context:
        user_prompt = CHATBOT_USER_WITH_CONTEXT.format(
            contract_context=contract_context[:3000],
            message=request.message,
            language_name=language_name,
        )
    else:
        user_prompt = CHATBOT_USER.format(
            message=request.message,
            language_name=language_name,
        )

    # Build messages array with history
    messages = [{"role": "system", "content": CHATBOT_SYSTEM}]

    # Add conversation history
    for msg in request.history[-10:]:  # Keep last 10 messages for context
        messages.append({
            "role": msg.role,
            "content": msg.content,
        })

    # Add current user message
    messages.append({"role": "user", "content": user_prompt})

    try:
        reply = await chat_completion_with_history(
            messages=messages,
            temperature=0.4,
        )

        return ChatResponse(reply=str(reply or "").strip(), language=request.language)

    except ConnectionError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except TimeoutError as e:
        raise HTTPException(status_code=504, detail=str(e))
    except Exception as e:
        logger.error(f"Chat endpoint error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Chat failed: {str(e)}. Please try again."
        )
