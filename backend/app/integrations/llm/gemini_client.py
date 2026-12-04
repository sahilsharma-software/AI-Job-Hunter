
from google import genai
from google.genai import types

from app.core.config import settings


class GeminiConfigurationError(Exception):
    """Raised when Gemini is not configured correctly."""


class GeminiGenerationError(Exception):
    """Raised when Gemini fails to generate a response."""


def generate_text(prompt: str) -> str:
    """
    Generate text using the configured Gemini model.

    The API key is loaded from application settings.
    The client is created per request and closed afterward.
    """

    if not settings.GEMINI_API_KEY:
        raise GeminiConfigurationError(
            "Gemini API key is not configured"
        )

    if not prompt or not prompt.strip():
        raise ValueError("Prompt cannot be empty")

    client = None

    try:
        client = genai.Client(
            api_key=settings.GEMINI_API_KEY
        )

        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=prompt,
            config=types.GenerateContentConfig(
                temperature=0.3,
                max_output_tokens=800,
            ),
        )

        generated_text = response.text

        if not generated_text or not generated_text.strip():
            raise GeminiGenerationError(
                "Gemini returned an empty response"
            )

        return generated_text.strip()

    except GeminiGenerationError:
        raise

    except Exception:
        # Do not expose API keys or provider internals.
        raise GeminiGenerationError(
            "Gemini generation failed. Please retry later."
        ) from None

    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass
