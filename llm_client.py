import re
import requests
from config import OLLAMA_URL


def ask_model(messages, model):
    response = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={"model": model, "messages": messages, "stream": False},
    )
    data = response.json()
    return data["message"]["content"]


def extract_json(text: str) -> str:
    """Strip markdown fences and return the JSON payload. Defensive for 3B models."""
    text = text.strip()

    # Prefer fenced block anywhere in the reply (models often wrap despite instructions)
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", text, re.IGNORECASE)
    if fence:
        return fence.group(1).strip()

    # Fall back: first JSON object or array substring
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start != -1 and end != -1 and end > start:
            return text[start : end + 1].strip()

    return text
