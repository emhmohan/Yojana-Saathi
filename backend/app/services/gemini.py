"""Thin wrapper over the Google Gemini API. Everything degrades gracefully without a key."""
import json
import logging

from .. import config

log = logging.getLogger(__name__)
_client = None
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]


def available() -> bool:
    return bool(config.GEMINI_API_KEY)


def client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=config.GEMINI_API_KEY)
    return _client


def embed(texts, task):
    """task is RETRIEVAL_DOCUMENT or RETRIEVAL_QUERY. Returns a list of vectors."""
    from google.genai import types

    out = []
    for i in range(0, len(texts), 100):
        res = client().models.embed_content(
            model=config.GEMINI_EMBED_MODEL,
            contents=texts[i : i + 100],
            config=types.EmbedContentConfig(task_type=task, output_dimensionality=768),
        )
        out += [e.values for e in res.embeddings]
    return out


SCRIPTS = {"Tamil": "Tamil (தமிழ் script)", "Hindi": "Hindi (Devanagari script)"}


def in_language(language):
    """Naming the script stops the model replying in English or in romanised text."""
    if language not in SCRIPTS:
        return "Write in simple English."
    return f"Write the ENTIRE reply in simple {SCRIPTS[language]}, even though the facts below are in English. Keep only official scheme names in English."


def generate(prompt, as_json=False):
    """Returns the model's text, or None if unavailable or every model fails."""
    if not available():
        return None
    options = {"response_mime_type": "application/json"} if as_json else None
    for model in dict.fromkeys([config.GEMINI_MODEL, *FALLBACK_MODELS]):
        try:
            text = client().models.generate_content(model=model, contents=prompt, config=options).text
            if text:
                return text
        except Exception:
            log.exception("Gemini generation failed with %s", model)
    return None


def generate_json(prompt):
    """Returns a dict, or None if the model gave nothing usable."""
    try:
        data = json.loads(generate(prompt, as_json=True) or "")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None
