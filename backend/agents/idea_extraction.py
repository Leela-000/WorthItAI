import json
import os
import re
from pathlib import Path
from dotenv import load_dotenv
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)

# Load API key from backend/.env
env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

# Connect to Groq (lazy fallback keeps module importable when env vars are missing)
_api_key = (os.getenv("GROQ_API_KEY") or "").strip()
client = Groq(api_key=_api_key, timeout=60.0) if _api_key else None


class IdeaExtractionConfigError(RuntimeError):
    """Raised when GROQ_API_KEY is missing or rejected."""


class IdeaExtractionError(RuntimeError):
    """Raised when Groq idea extraction fails or returns unusable output."""


def _get_groq_client():
    global client
    if client is not None:
        return client
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        raise IdeaExtractionConfigError(
            "GROQ_API_KEY is not configured. Add it to backend/.env locally or Render environment variables."
        )
    client = Groq(api_key=api_key, timeout=60.0)
    return client


def _parse_json_object(raw_text: str) -> dict:
    if not raw_text or not isinstance(raw_text, str):
        raise IdeaExtractionError("Groq returned an empty response during idea extraction.")

    cleaned = raw_text.strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    candidate = fenced.group(1) if fenced else None
    if not candidate:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = cleaned[start : end + 1]

    if candidate:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise IdeaExtractionError("Groq returned malformed JSON during idea extraction.") from exc

    raise IdeaExtractionError("Groq response did not contain a valid JSON object.")


def _first_non_empty(*values):
    for val in values:
        if val is None:
            continue
        text = str(val).strip()
        if text:
            return text
    return None


def extract_idea(idea_text):
    if not idea_text or not isinstance(idea_text, str) or not idea_text.strip():
        raise ValueError("Startup idea text cannot be empty.")

    prompt = f"""
    Analyze the following startup idea.

    Extract these details:
    1. Startup name
    2. Industry
    3. Problem
    4. Proposed solution
    5. Target audience
    6. Short summary

    Return the result using exactly these JSON keys:
    startup_name, industry, problem, solution, target_audience, summary.

    Startup Idea:
    {idea_text.strip()}
    """

    groq_client = _get_groq_client()
    model_name = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()

    try:
        kwargs = {
            "model": model_name,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You extract structured startup details from user ideas. "
                        "Always respond with a single valid JSON object containing: "
                        "startup_name, industry, problem, solution, target_audience, summary."
                    ),
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            "response_format": {"type": "json_object"},
        }
        if "gpt-oss" in model_name.lower():
            kwargs["reasoning_effort"] = "low"
        response = groq_client.chat.completions.create(**kwargs)
    except AuthenticationError as exc:
        raise IdeaExtractionConfigError(
            "Groq API authentication failed. Please verify GROQ_API_KEY."
        ) from exc
    except RateLimitError as exc:
        raise IdeaExtractionError(
            "Groq API rate limit reached. Please wait briefly and try again."
        ) from exc
    except (APIConnectionError, APITimeoutError) as exc:
        raise IdeaExtractionError(
            "Could not reach Groq API (connection or timeout error). Please retry."
        ) from exc
    except APIStatusError as exc:
        raise IdeaExtractionError(
            f"Groq API returned an error (status {exc.status_code}) for model '{model_name}'."
        ) from exc
    except Exception as exc:
        raise IdeaExtractionError(
            f"Groq idea extraction request failed: {type(exc).__name__}."
        ) from exc

    choices = getattr(response, "choices", None) or []
    raw_content = choices[0].message.content if choices and getattr(choices[0], "message", None) else None
    data = _parse_json_object(raw_content)

    extracted_details = {
        "startup_name": _first_non_empty(data.get("startup_name"), data.get("Startup name"), data.get("name")),
        "industry": _first_non_empty(data.get("industry"), data.get("Industry")),
        "problem": _first_non_empty(data.get("problem"), data.get("Problem")),
        "solution": _first_non_empty(
            data.get("solution"),
            data.get("proposed_solution"),
            data.get("Proposed solution"),
        ),
        "target_audience": _first_non_empty(data.get("target_audience"), data.get("Target audience")),
        "summary": _first_non_empty(
            data.get("summary"),
            data.get("short_summary"),
            data.get("Short summary"),
        ),
    }

    if not any(extracted_details[k] for k in ("problem", "solution", "summary")):
        raise IdeaExtractionError(
            "AI idea extraction returned incomplete startup details. Please add a bit more detail and retry."
        )

    return extracted_details
