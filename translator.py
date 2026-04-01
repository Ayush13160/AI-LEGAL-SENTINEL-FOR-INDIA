"""
Translation service — uses Ollama Mistral to translate text to Indian languages.
"""

import logging
from backend.services.ollama_client import chat_completion
from backend.prompts.templates import (
    TRANSLATION_SYSTEM,
    TRANSLATION_USER,
    get_language_name,
)

logger = logging.getLogger(__name__)


async def translate_text(
    text: str,
    target_language: str,
    source_language: str = "en",
) -> str:
    """
    Translate text to the target Indian language using Ollama Mistral.
    """
    if target_language == source_language:
        return text

    target_name = get_language_name(target_language)
    source_name = get_language_name(source_language)

    user_prompt = TRANSLATION_USER.format(
        source_language=source_name,
        target_language=target_name,
        text=text,
    )

    try:
        translated = await chat_completion(
            system_prompt=TRANSLATION_SYSTEM,
            user_prompt=user_prompt,
            temperature=0.2,
        )

        # Clean up — remove any preamble the model might add
        translated = translated.strip()

        # Remove common preambles
        preambles = [
            "Here is the translation:",
            "Here's the translation:",
            "Translation:",
            "Translated text:",
        ]
        for p in preambles:
            if translated.lower().startswith(p.lower()):
                translated = translated[len(p):].strip()

        # Remove surrounding quotes if present
        if (translated.startswith('"') and translated.endswith('"')) or \
           (translated.startswith("'") and translated.endswith("'")):
            translated = translated[1:-1]

        logger.info(f"Translated {len(text)} chars from {source_language} to {target_language}")
        return translated

    except Exception as e:
        logger.error(f"Translation error: {e}")
        raise RuntimeError(f"Translation failed: {str(e)}")
