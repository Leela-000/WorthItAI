import logging
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from agents.conversational_advisor import (
    AdvisorConfigurationError,
    AdvisorInputError,
    AdvisorRequestError,
    ConversationMemory,
    _get_api_configuration,
    conversational_advisor,
)
import routes.conversation_routes as conversation_routes
from main import app


class FakeCompletions:
    def __init__(self, answer="Verified research plus practical next steps.", error=None):
        self.answer = answer
        self.error = error
        self.last_request = None
        self.create_calls = 0

    def create(self, **kwargs):
        self.create_calls += 1
        self.last_request = kwargs
        if self.error:
            raise self.error
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=self.answer)
                )
            ]
        )


class FakeGroq:
    def __init__(self, answer=None, error=None):
        self.chat = SimpleNamespace(
            completions=FakeCompletions(answer=answer, error=error)
        )


SAMPLE_CONTEXT = {
    "startup_idea": {
        "startup_name": "FoodBridge",
        "industry": "Food & Nutrition",
        "problem": "Local buyers need convenient access to home-cooked food.",
        "solution": "A marketplace for nearby home-cooked meals.",
        "target_audience": "Working professionals",
    },
    "market_analysis": {"market_insights": ["Fresh-meal demand is growing."]},
    "market_opportunity": {
        "recommended_target_segment": {"segment_name": "Urban professionals"}
    },
    "competitor_analysis": {
        "competitors": [{"name": "Local meal delivery service"}]
    },
}


def test_normal_question_answering():
    client = FakeGroq(answer="Focus on the customer repeat-purchase loop.")
    result = conversational_advisor(
        "How can I differentiate my product?",
        SAMPLE_CONTEXT,
        llm_client=client,
    )
    assert result["status"] == "success"
    assert result["agent"] == "Conversational Advisor"
    assert "repeat-purchase" in result["answer"]


def test_follow_up_history_is_sent_to_llm():
    client = FakeGroq(answer="The first feature should support repeat orders.")
    result = conversational_advisor(
        "Which feature should I build first?",
        SAMPLE_CONTEXT,
        [
            {"role": "user", "content": "How can I differentiate my product?"},
            {"role": "assistant", "content": "Focus on repeat customer ordering."},
        ],
        llm_client=client,
    )
    sent_messages = client.chat.completions.last_request["messages"]
    assert sent_messages[-2:] == [
        {"role": "assistant", "content": "Focus on repeat customer ordering."},
        {"role": "user", "content": "Which feature should I build first?"},
    ]
    assert result["status"] == "success"


def test_missing_research_context_reports_all_available_areas():
    client = FakeGroq(answer="Ask users before building features.")
    result = conversational_advisor("What should I focus on?", None, llm_client=client)
    assert len(result["unavailable_research"]) == 6
    assert result["references"] == []


def test_optional_teammate_outputs_can_be_missing():
    client = FakeGroq(answer="SWOT research was not supplied.")
    result = conversational_advisor(
        "What are the biggest risks?",
        {"startup_idea": {"startup_name": "FoodBridge"}},
        llm_client=client,
    )
    assert "SWOT and Risk Analysis" in result["unavailable_research"]
    assert "MVP Feature Recommendations" in result["unavailable_research"]
    assert "Go-To-Market Strategy" in result["unavailable_research"]


@pytest.mark.parametrize("question", ["", "   ", None])
def test_invalid_empty_question(question):
    with pytest.raises(AdvisorInputError):
        conversational_advisor(question, SAMPLE_CONTEXT, llm_client=FakeGroq())


def test_missing_api_configuration(monkeypatch):
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(AdvisorConfigurationError):
        conversational_advisor("Who is my audience?", SAMPLE_CONTEXT)


@pytest.mark.parametrize(
    ("configured_url", "expected_url"),
    [
        ("https://api.groq.com", "https://api.groq.com"),
        ("https://api.groq.com/openai/v1", "https://api.groq.com"),
        (
            "https://api.groq.com/openai/v1/openai/v1",
            "https://api.groq.com",
        ),
        ("https://proxy.example/v2", "https://proxy.example/v2"),
    ],
)
def test_groq_base_url_removes_sdk_endpoint_suffix(
    monkeypatch,
    configured_url,
    expected_url,
):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", configured_url)

    _, base_url, _ = _get_api_configuration()

    assert base_url == expected_url


def test_default_model_is_a_supported_groq_model(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    _, _, model = _get_api_configuration()

    assert model == "openai/gpt-oss-120b"


def test_configured_model_is_sent_to_groq(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-120b")
    client = FakeGroq(answer="Build a narrow MVP.")

    conversational_advisor(
        "What should I do next?",
        SAMPLE_CONTEXT,
        llm_client=client,
    )

    assert client.chat.completions.last_request["model"] == "openai/gpt-oss-120b"


def test_invalid_api_key_is_classified_as_service_configuration_failure():
    error = RuntimeError("401 authentication failed: invalid api key")
    with pytest.raises(AdvisorRequestError) as exc:
        conversational_advisor("Are competitors strong?", SAMPLE_CONTEXT, llm_client=FakeGroq(error=error))
    assert exc.value.status_code == 503
    assert exc.value.upstream_status_code == 401
    assert exc.value.original_exception is error
    assert exc.value.__cause__ is error


def test_rate_limit_timeout_and_connection_failures():
    cases = [
        (RuntimeError("429 rate limit exceeded"), 429),
        (RuntimeError("request timed out"), 504),
        (RuntimeError("connection failed"), 503),
    ]
    for error, expected_status in cases:
        with pytest.raises(AdvisorRequestError) as exc:
            conversational_advisor("What next?", SAMPLE_CONTEXT, llm_client=FakeGroq(error=error))
        assert exc.value.status_code == expected_status


def test_upstream_error_details_are_logged_without_secrets_and_retried(monkeypatch, caplog):
    class UpstreamError(RuntimeError):
        status_code = 503
        request_id = "req-123"
        body = {
            "error": {
                "message": "temporary upstream failure; api_key=sk-secret Authorization: Bearer abc123"
            }
        }

    client = FakeGroq(error=UpstreamError("generic SDK wrapper text"))
    delays = []
    monkeypatch.setattr("agents.conversational_advisor.time.sleep", delays.append)

    with caplog.at_level(logging.ERROR, logger="agents.conversational_advisor"):
        with pytest.raises(AdvisorRequestError) as exc:
            conversational_advisor("What next?", SAMPLE_CONTEXT, llm_client=client)

    assert exc.value.status_code == 503
    assert exc.value.upstream_status_code == 503
    assert "temporary upstream failure" in str(exc.value)
    assert exc.value.request_id == "req-123"
    assert isinstance(exc.value.original_exception, UpstreamError)
    assert client.chat.completions.create_calls == 3
    assert client.chat.completions.last_request is not None
    assert delays == [0.25, 0.5]
    assert "exception_type=UpstreamError" in caplog.text
    assert "upstream_status_code=503" in caplog.text
    assert "request_id=req-123" in caplog.text
    assert "[REDACTED]" in caplog.text
    assert "sk-secret" not in caplog.text
    assert "abc123" not in caplog.text


def test_response_request_id_is_read_from_upstream_headers():
    error = RuntimeError("upstream unavailable")
    error.status_code = 502
    error.response = SimpleNamespace(headers={"x-request-id": "req-header-456"})

    with pytest.raises(AdvisorRequestError) as exc:
        conversational_advisor("What next?", SAMPLE_CONTEXT, llm_client=FakeGroq(error=error))

    assert exc.value.request_id == "req-header-456"


def test_malformed_llm_response():
    client = SimpleNamespace(
        chat=SimpleNamespace(
            completions=SimpleNamespace(
                create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=""))])
            )
        )
    )
    with pytest.raises(AdvisorRequestError):
        conversational_advisor("What next?", SAMPLE_CONTEXT, llm_client=client)


def test_research_sources_are_preserved_as_references():
    client = FakeGroq(answer="Use the supplied source.")
    context = {
        **SAMPLE_CONTEXT,
        "market_analysis": {
            "sources": [
                {"title": "Industry report", "url": "https://example.com/report"}
            ]
        },
    }
    result = conversational_advisor("Is there demand?", context, llm_client=client)
    assert result["references"] == [
        {"title": "Industry report", "url": "https://example.com/report"}
    ]


def test_conversation_memory_isolated_by_owner_and_idea():
    memory = ConversationMemory()
    memory.append("user-a", "1", "session-1", [{"role": "user", "content": "private"}])
    memory.append("user-a", "2", "session-1", [{"role": "user", "content": "other idea"}])
    assert memory.get("user-a", "1", "session-1") == [{"role": "user", "content": "private"}]
    assert memory.get("user-a", "2", "session-1") == [{"role": "user", "content": "other idea"}]
    assert memory.get("user-b", "1", "session-1") == []


def test_history_growth_is_bounded():
    memory = ConversationMemory(max_messages=10)
    memory.append(
        "user-a",
        "1",
        "session-1",
        [{"role": "user", "content": f"message-{index}"} for index in range(20)],
    )
    history = memory.get("user-a", "1", "session-1")
    assert len(history) == 10
    assert history[0]["content"] == "message-10"


def test_existing_research_context_shapes_are_accepted():
    client = FakeGroq(answer="Use the market opportunity segment.")
    context = {
        "extracted_details": SAMPLE_CONTEXT["startup_idea"],
        "market_analysis": SAMPLE_CONTEXT["market_analysis"],
        "market_opportunity": SAMPLE_CONTEXT["market_opportunity"],
        "competitor_analysis": SAMPLE_CONTEXT["competitor_analysis"],
    }
    result = conversational_advisor("Who is the target audience?", context, llm_client=client)
    assert result["status"] == "success"


def test_fastapi_endpoint_validation_and_success(monkeypatch):
    monkeypatch.setattr(
        conversation_routes,
        "conversational_advisor",
        lambda question, research_context, conversation_history=None: {
            "agent": "Conversational Advisor",
            "status": "success",
            "answer": "Build a narrow MVP.",
            "unavailable_research": ["SWOT and Risk Analysis"],
            "references": [],
        },
    )
    with TestClient(app) as client:
        valid = client.post(
            "/api/conversations/advisor",
            json={
                "question": "Which MVP features should I build first?",
                "startup_idea": {"startup_name": "FoodBridge"},
                "research_context": {"market_opportunity": {"status": "completed"}},
            },
        )
        invalid = client.post(
            "/api/conversations/advisor",
            json={"question": "  "},
        )

    assert valid.status_code == 200
    assert valid.json()["answer"] == "Build a narrow MVP."
    assert valid.json()["session_id"]
    assert invalid.status_code == 422


def test_conversational_advisor_is_documented_in_openapi():
    operation = app.openapi()["paths"]["/api/conversations/advisor"]["post"]

    assert "Conversational Advisor" in operation["tags"]
    assert operation["requestBody"]["content"]["application/json"]["schema"]
    assert "200" in operation["responses"]


@pytest.mark.parametrize(
    ("upstream_status", "http_status"),
    [(500, 500), (503, 503), (504, 504), (401, 503), (429, 429)],
)
def test_fastapi_endpoint_preserves_mapped_upstream_status(
    monkeypatch,
    upstream_status,
    http_status,
):
    monkeypatch.setattr(
        conversation_routes,
        "conversational_advisor",
        lambda **kwargs: (_ for _ in ()).throw(
            AdvisorRequestError(
                f"Groq returned HTTP {upstream_status}: upstream diagnostic",
                http_status,
                upstream_status_code=upstream_status,
            )
        ),
    )

    with TestClient(app) as client:
        response = client.post(
            "/api/conversations/advisor",
            json={"question": "What should I do next?"},
        )

    assert response.status_code == http_status
    assert "upstream diagnostic" in response.json()["detail"]
