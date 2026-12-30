
"""Conversational startup advisor using Groq and generic research context."""

import json
import logging
import os
import re
import time
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from dotenv import load_dotenv
from groq import Groq


env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

AGENT_NAME = "Conversational Advisor"
GROQ_TIMEOUT_SECONDS = 60.0
MAX_HISTORY_MESSAGES = 10
MAX_GROQ_ATTEMPTS = 3
GROQ_RETRY_DELAY_SECONDS = 0.25
logger = logging.getLogger(__name__)

_SECRET_PATTERNS = (
    (re.compile(r"(?i)\b(authorization\s*[:=]\s*)(?:bearer\s+)?[^\s,;]+"), r"\1[REDACTED]"),
    (re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9._~+/-]+=*"), r"\1[REDACTED]"),
    (
        re.compile(r"(?i)\b(api[\s_-]?key|token|secret|password)(\s*[:=]\s*)[\"']?[^\"'\s,;}]+"),
        r"\1\2[REDACTED]",
    ),
)


class AdvisorInputError(ValueError):
    """Raised for invalid conversational advisor input."""


class AdvisorConfigurationError(RuntimeError):
    """Raised when the Groq configuration is incomplete."""


class AdvisorRequestError(RuntimeError):
    """Raised for Groq authentication, rate, timeout, and API failures."""

    def __init__(
        self,
        message: str,
        status_code: Optional[int] = None,
        *,
        upstream_status_code: Optional[int] = None,
        request_id: Optional[str] = None,
        original_exception: Optional[BaseException] = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.upstream_status_code = upstream_status_code
        self.request_id = request_id
        self.original_exception = original_exception


def safe_error_message(message: Any) -> str:
    if not isinstance(message, str):
        message = str(message) if message is not None else "No upstream error message was provided."
    message = " ".join(message.split())[:500]
    for pattern, replacement in _SECRET_PATTERNS:
        message = pattern.sub(replacement, message)
    return message


def _upstream_error_message(exc: BaseException) -> str:
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        error = body.get("error", body)
        if isinstance(error, dict) and error.get("message"):
            return safe_error_message(error["message"])
        if isinstance(error, str):
            return safe_error_message(error)

    message = getattr(exc, "message", None)
    return safe_error_message(message or str(exc))


def _upstream_status_code(exc: BaseException) -> Optional[int]:
    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        status_code = getattr(exc, "status", None)
    if status_code is None:
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
    if status_code is None:
        match = re.search(r"\b(401|403|429|5\d{2})\b", str(exc))
        if match:
            status_code = match.group(1)
    try:
        return int(status_code) if status_code is not None else None
    except (TypeError, ValueError):
        return None


def _upstream_request_id(exc: BaseException) -> Optional[str]:
    request_id = getattr(exc, "request_id", None)
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    if not request_id and headers:
        request_id = headers.get("x-request-id") or headers.get("request-id")
    if request_id is None:
        return None
    return safe_error_message(str(request_id))[:128]


def _public_error_status(
    upstream_status_code: Optional[int],
    exc: BaseException,
) -> int:
    if upstream_status_code == 429:
        return 429
    if upstream_status_code in (401, 403):
        # These refer to the server's Groq credentials, not the API caller's.
        return 503
    if upstream_status_code is not None and 500 <= upstream_status_code <= 599:
        return upstream_status_code

    error_description = f"{type(exc).__name__} {exc}".lower()
    if "timeout" in error_description or "timed out" in error_description:
        return 504
    if "connection" in error_description or "network" in error_description:
        return 503
    return 502


def _advisor_request_error(exc: BaseException) -> AdvisorRequestError:
    upstream_status_code = _upstream_status_code(exc)
    request_id = _upstream_request_id(exc)
    safe_message = _upstream_error_message(exc)
    status_code = _public_error_status(upstream_status_code, exc)

    if upstream_status_code is None:
        message = safe_message
    else:
        message = f"Groq returned HTTP {upstream_status_code}: {safe_message}"

    logger.error(
        "Groq conversational request failed: exception_type=%s upstream_status_code=%s "
        "request_id=%s error=%s",
        type(exc).__name__,
        upstream_status_code,
        request_id or "unavailable",
        safe_message,
    )
    return AdvisorRequestError(
        message,
        status_code,
        upstream_status_code=upstream_status_code,
        request_id=request_id,
        original_exception=exc,
    )


SYSTEM_PROMPT = """
You are WorthIt AI's Conversational Startup Advisor.

Use only the supplied research context as evidence for factual claims.
Clearly label:
- "Verified research finding" for supported claims in the supplied context.
- "AI-generated suggestion" for recommendations or ideas you derive.

Rules:
1. Use the startup details and previous conversation to answer follow-ups.
2. Never invent competitors, statistics, prices, market size, sources, or findings.
3. If a research area is unavailable, state that it was not supplied.
4. Give practical, actionable recommendations and explain your reasoning.
5. Ask for missing information only when it materially improves the answer.
6. Do not claim that a startup will definitely succeed or fail.
7. Keep responses concise and useful.
"""


CONTEXT_FIELDS = {
    "market_analysis": "Market Analysis",
    "market_opportunity": "Market Opportunity",
    "competitor_analysis": "Competitor Analysis",
    "swot_analysis": "SWOT and Risk Analysis",
    "mvp_recommendations": "MVP Feature Recommendations",
    "gtm_strategy": "Go-To-Market Strategy",
}


def _get_api_configuration() -> tuple[str, str, str]:
    api_key = os.getenv("LLM_API_KEY") or os.getenv("GROQ_API_KEY")
    configured_base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com").rstrip("/")
    base_url_parts = urlsplit(configured_base_url)
    base_path = base_url_parts.path.rstrip("/")
    api_path_suffix = "/openai/v1"
    while base_path.lower().endswith(api_path_suffix):
        base_path = base_path[:-len(api_path_suffix)].rstrip("/")
    base_url = urlunsplit((
        base_url_parts.scheme,
        base_url_parts.netloc,
        base_path,
        base_url_parts.query,
        base_url_parts.fragment,
    )).rstrip("/")
    model = os.getenv(
        "LLM_MODEL",
        os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    )
    if not api_key:
        raise AdvisorConfigurationError(
            "Groq API key is not configured. Set GROQ_API_KEY or LLM_API_KEY."
        )
    return api_key, base_url, model


def _get_groq_client(llm_client: Optional[Any] = None) -> Any:
    if llm_client is not None:
        return llm_client
    api_key, base_url, _ = _get_api_configuration()
    return Groq(
        api_key=api_key,
        base_url=base_url,
        timeout=GROQ_TIMEOUT_SECONDS,
    )


def _prepare_context(research_context: Any) -> str:
    if research_context is None:
        return "No startup research information was provided."
    if isinstance(research_context, str):
        return research_context.strip() or "No startup research information was provided."
    try:
        return json.dumps(research_context, indent=2, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(research_context)


def _prepare_history(
    conversation_history: Optional[List[Dict[str, str]]],
) -> List[Dict[str, str]]:
    if not conversation_history:
        return []

    messages: List[Dict[str, str]] = []
    for message in conversation_history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if role not in ("user", "assistant"):
            continue
        if not isinstance(content, str) or not content.strip():
            continue
        messages.append({"role": role, "content": content.strip()})
    return messages


def unavailable_research(research_context: Any) -> List[str]:
    """Return human-readable names of research areas not supplied."""
    if not isinstance(research_context, dict):
        return list(CONTEXT_FIELDS.values())

    missing: List[str] = []
    for key, label in CONTEXT_FIELDS.items():
        value = research_context.get(key)
        if value is None:
            missing.append(label)
        elif isinstance(value, (dict, list, str)) and not value:
            missing.append(label)
    return missing


def extract_research_references(research_context: Any) -> List[Dict[str, str]]:
    """Collect source/title/url pairs without inventing references."""
    references: List[Dict[str, str]] = []
    seen = set()

    def visit(value: Any) -> None:
        if len(references) >= 20:
            return
        if isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, dict):
            title = value.get("title") or value.get("source_title")
            url = value.get("url") or value.get("source_url")
            if isinstance(url, str) and url.strip():
                key = (str(title or "").strip(), url.strip())
                if key not in seen:
                    seen.add(key)
                    references.append({
                        "title": str(title).strip() if title else "Research source",
                        "url": url.strip(),
                    })
            for nested in value.values():
                visit(nested)

    visit(research_context)
    return references


class ConversationMemory:
    """Process-local, bounded conversation memory for API request isolation."""

    def __init__(self, max_messages: int = MAX_HISTORY_MESSAGES, max_sessions: int = 200):
        self.max_messages = max_messages
        self.max_sessions = max_sessions
        self._sessions: Dict[tuple[str, str, str], List[Dict[str, str]]] = {}
        self._lock = RLock()

    def get(self, owner: str, idea: str, session_id: str) -> List[Dict[str, str]]:
        key = (owner, idea, session_id)
        with self._lock:
            return [dict(message) for message in self._sessions.get(key, [])]

    def append(
        self,
        owner: str,
        idea: str,
        session_id: str,
        messages: List[Dict[str, str]],
    ) -> None:
        key = (owner, idea, session_id)
        with self._lock:
            current = self._sessions.setdefault(key, [])
            current.extend(messages)
            self._sessions[key] = current[-self.max_messages:]

            if len(self._sessions) > self.max_sessions:
                oldest_key = next(iter(self._sessions))
                del self._sessions[oldest_key]

    @staticmethod
    def new_session_id() -> str:
        return str(uuid4())


def _extract_answer(response: Any) -> str:
    if hasattr(response, "choices"):
        choices = response.choices
    elif isinstance(response, dict):
        choices = response.get("choices")
    else:
        choices = None

    if not choices:
        raise AdvisorRequestError("The LLM returned no choices.")
    first = choices[0]
    message = getattr(first, "message", None) if not isinstance(first, dict) else first.get("message")
    answer = getattr(message, "content", None) if not isinstance(message, dict) else message.get("content")
    if not isinstance(answer, str) or not answer.strip():
        raise AdvisorRequestError("The LLM returned an empty or malformed response.")
    return answer.strip()


def conversational_advisor(
    question: str,
    research_context: Any = None,
    conversation_history: Optional[List[Dict[str, str]]] = None,
    llm_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Generate an advisory answer from supplied research and conversation history.

    Optional teammate fields are accepted in the generic context only. This
    function never imports or calls those teammate agents.
    """
    if not isinstance(question, str) or not question.strip():
        raise AdvisorInputError("Please provide a valid, non-empty question.")
    if len(question.strip()) > 4000:
        raise AdvisorInputError("Question must be 4000 characters or fewer.")

    client = _get_groq_client(llm_client)
    _, _, model = _get_api_configuration() if llm_client is None else (None, None, os.getenv(
        "LLM_MODEL",
        os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    ))

    context = _prepare_context(research_context)
    history = _prepare_history(conversation_history)
    missing = unavailable_research(research_context)

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "system",
            "content": (
                "SUPPLIED RESEARCH CONTEXT:\n"
                + context
                + "\n\nUnavailable research areas: "
                + (", ".join(missing) if missing else "None")
            ),
        },
        *history,
        {"role": "user", "content": question.strip()},
    ]

    for attempt in range(MAX_GROQ_ATTEMPTS):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0.3,
                max_tokens=1000,
            )
            break
        except Exception as exc:
            upstream_status_code = _upstream_status_code(exc)
            retryable = upstream_status_code in (500, 502, 503, 504)
            if retryable and attempt < MAX_GROQ_ATTEMPTS - 1:
                time.sleep(GROQ_RETRY_DELAY_SECONDS * (attempt + 1))
                continue
            raise _advisor_request_error(exc) from exc

    answer = _extract_answer(response)
    return {
        "agent": AGENT_NAME,
        "status": "success",
        "answer": answer,
        "unavailable_research": missing,
        "references": extract_research_references(research_context),
    }
