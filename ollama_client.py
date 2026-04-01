"""
Async HTTP client wrapper for Ollama REST API.
Communicates with local Ollama instance at localhost:11434.
"""

import httpx
import json
import logging

logger = logging.getLogger(__name__)

OLLAMA_BASE_URL = "http://localhost:11434"
MODEL_NAME = "mistral:latest"
REQUEST_TIMEOUT = 300.0  # 5 minutes — LLM can be slow on large contracts


async def chat_completion(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.3,
    max_retries: int = 2,
) -> str:
    """
    Send a chat completion request to Ollama and return the response text.
    Uses the /api/chat endpoint with stream=false for complete responses.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    return await chat_completion_with_history(messages, temperature, max_retries)


async def chat_completion_with_history(
    messages: list[dict],
    temperature: float = 0.3,
    max_retries: int = 2,
) -> str:
    """
    Send a chat completion request with full message history.
    """
    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": 4096,
        },
    }

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(
                    f"{OLLAMA_BASE_URL}/api/chat",
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                return data["message"]["content"]
        except httpx.ConnectError as e:
            last_error = e
            logger.error(f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. Is it running?")
            raise ConnectionError(
                f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
                "Please ensure Ollama is running (run 'ollama serve' in terminal)."
            ) from e
        except httpx.TimeoutException as e:
            last_error = e
            logger.warning(f"Ollama request timed out (attempt {attempt + 1}/{max_retries + 1})")
            if attempt == max_retries:
                raise TimeoutError(
                    "Ollama took too long to respond. The contract may be too large "
                    "or the model is still loading. Try again."
                ) from e
        except httpx.HTTPStatusError as e:
            last_error = e
            logger.error(f"Ollama returned HTTP {e.response.status_code}: {e.response.text}")
            raise RuntimeError(f"Ollama error: {e.response.text}") from e
        except Exception as e:
            last_error = e
            logger.error(f"Unexpected error calling Ollama: {e}")
            if attempt == max_retries:
                raise

    raise RuntimeError(f"Failed after {max_retries + 1} attempts: {last_error}")


async def check_health() -> dict:
    """Check if Ollama is running and the model is available."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # Check if Ollama is running
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            resp.raise_for_status()
            data = resp.json()

            models = [m["name"] for m in data.get("models", [])]
            mistral_available = any("mistral" in m for m in models)

            return {
                "ollama_running": True,
                "models": models,
                "mistral_available": mistral_available,
            }
    except httpx.ConnectError:
        return {
            "ollama_running": False,
            "models": [],
            "mistral_available": False,
        }
    except Exception as e:
        return {
            "ollama_running": False,
            "models": [],
            "mistral_available": False,
            "error": str(e),
        }
