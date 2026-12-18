import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base  # noqa: E402
from main import app  # noqa: E402
from routes import idea_routes  # noqa: E402
import models  # noqa: E402
from schemas import (  # noqa: E402
    CompetitorAnalysisRequest,
    CompetitorAnalysisResult,
    SwotRiskAnalysisResult,
)
from agents.competitor_analysis import (  # noqa: E402
    CompetitorAnalysisGenerationError,
    CompetitorResearchUnavailableError,
)
from agents.market_opportunity import analyze_market_opportunity  # noqa: E402
from tests.test_market_opportunity import (  # noqa: E402
    _make_fake_groq_client,
    _sample_sources,
    _valid_b2c_payload,
)


EXTRACTED = {
    "startup_name": "StudyFlow AI",
    "industry": "Education & Learning",
    "problem": "Students struggle with unstructured study.",
    "solution": "AI adaptive study planner.",
    "target_audience": "College STEM students",
    "summary": "AI adaptive study roadmap platform.",
}


@pytest.fixture()
def isolated_client(tmp_path):
    db_file = tmp_path / "test_competitor_api.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[idea_routes.get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _market_opportunity_result():
    return analyze_market_opportunity(
        extracted_details=EXTRACTED,
        search_fn=lambda query, **kwargs: _sample_sources()[:2],
        llm_client=_make_fake_groq_client(_valid_b2c_payload()),
    )


def _stub_submit_dependencies(monkeypatch, market_opportunity_result, competitor_fn):
    monkeypatch.setattr(idea_routes, "extract_idea", lambda idea_text: dict(EXTRACTED))
    monkeypatch.setattr(idea_routes, "search_web", lambda query: _sample_sources()[:2])
    monkeypatch.setattr(
        idea_routes,
        "analyze_market",
        lambda details, web_results: {
            "market_insights": [{"title": "preserved"}],
            "existing_solutions": [],
            "research_signals": [],
        },
    )
    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        lambda **kwargs: market_opportunity_result,
    )
    monkeypatch.setattr(idea_routes, "analyze_competitors", competitor_fn)
    monkeypatch.setattr(
        idea_routes,
        "analyze_swot_risk",
        lambda **kwargs: SwotRiskAnalysisResult(status="completed"),
    )


def test_competitor_route_is_registered_before_idea_lookup():
    signatures = []
    for route in idea_routes.router.routes:
        signatures.append((getattr(route, "methods", set()), getattr(route, "path", "")))
    competitor_index = signatures.index(({"POST"}, "/competitor-analysis"))
    idea_lookup_index = next(
        index
        for index, (methods, path) in enumerate(signatures)
        if "GET" in methods and path == "/{idea_id}"
    )
    assert competitor_index < idea_lookup_index


def test_competitor_request_accepts_market_opportunity_output():
    market_opportunity = _market_opportunity_result().model_dump()
    request = CompetitorAnalysisRequest(
        idea_id=None,
        extracted_details=EXTRACTED,
        customer_segments=market_opportunity["customer_segments"],
        recommended_target_segment=market_opportunity["recommended_target_segment"],
        existing_sources=market_opportunity["sources"],
        existing_web_results=_sample_sources()[:2],
    )
    assert request.customer_segments
    assert request.customer_segments[0].segment_name
    assert request.recommended_target_segment.segment_name
    assert request.existing_sources


def test_submit_passes_market_opportunity_context(isolated_client, monkeypatch):
    market_opportunity = _market_opportunity_result()
    calls = []

    def _capture(**kwargs):
        calls.append(kwargs)
        return CompetitorAnalysisResult(status="completed")

    _stub_submit_dependencies(monkeypatch, market_opportunity, _capture)
    response = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert response.status_code == 200
    body = response.json()
    dumped = market_opportunity.model_dump()
    assert len(calls) == 1
    assert calls[0]["customer_segments"] == dumped["customer_segments"]
    assert calls[0]["recommended_target_segment"] == dumped["recommended_target_segment"]
    assert calls[0]["existing_sources"] == dumped["sources"]
    assert calls[0]["existing_web_results"] == _sample_sources()[:2]
    assert calls[0]["extracted_details"]["idea_text"].startswith("An AI personalized")
    assert body["market_analysis"]["market_insights"] == [{"title": "preserved"}]
    assert body["market_opportunity_status"] == "completed"
    assert body["competitor_analysis_status"] == "completed"
    assert body["competitor_analysis_error"] is None
    assert not hasattr(models, "CompetitorAnalysis")


def test_submit_competitor_research_failure_preserves_other_results(isolated_client, monkeypatch):
    market_opportunity = _market_opportunity_result()

    def _raise(**kwargs):
        raise CompetitorResearchUnavailableError("Tavily competitor failure")

    _stub_submit_dependencies(monkeypatch, market_opportunity, _raise)
    response = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Idea submitted and analyzed successfully!"
    assert body["market_analysis"]["market_insights"] == [{"title": "preserved"}]
    assert body["market_opportunity"]["market_overview"]["industry"] == "Education & Learning"
    assert body["market_opportunity_status"] == "completed"
    assert body["market_opportunity_error"] is None
    assert body["competitor_analysis"] is None
    assert body["competitor_analysis_status"] == "error"
    assert "Tavily competitor failure" in body["competitor_analysis_error"]


def test_submit_unexpected_competitor_failure_uses_generic_message(isolated_client, monkeypatch):
    def _raise(**kwargs):
        raise RuntimeError("boom")

    _stub_submit_dependencies(monkeypatch, _market_opportunity_result(), _raise)
    response = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["competitor_analysis"] is None
    assert body["competitor_analysis_status"] == "error"
    assert body["competitor_analysis_error"] == "Competitor analysis encountered an unexpected error."
    assert body["market_opportunity_status"] == "completed"


def test_competitor_endpoint_returns_analysis_without_persistence(isolated_client, monkeypatch):
    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        lambda **kwargs: CompetitorAnalysisResult(status="insufficient_data", limitations=["none verified"]),
    )
    response = isolated_client.post(
        "/api/ideas/competitor-analysis",
        json={
            "idea_id": 99999,
            "extracted_details": EXTRACTED,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Competitor analysis completed successfully!"
    assert body["idea_id"] == 99999
    assert body["competitor_analysis_status"] == "insufficient_data"
    assert body["competitor_analysis"]["limitations"] == ["none verified"]
    assert body["error"] is None
    missing = isolated_client.get("/api/ideas/99999")
    assert missing.status_code == 404


def test_competitor_endpoint_accepts_market_opportunity_payload(isolated_client, monkeypatch):
    market_opportunity = _market_opportunity_result().model_dump()
    seen = {}

    def _capture(**kwargs):
        seen.update(kwargs)
        return CompetitorAnalysisResult(status="partial")

    monkeypatch.setattr(idea_routes, "analyze_competitors", _capture)
    response = isolated_client.post(
        "/api/ideas/competitor-analysis",
        json={
            "extracted_details": EXTRACTED,
            "customer_segments": market_opportunity["customer_segments"],
            "recommended_target_segment": market_opportunity["recommended_target_segment"],
            "existing_sources": market_opportunity["sources"],
            "existing_web_results": _sample_sources()[:2],
        },
    )
    assert response.status_code == 200, response.text
    assert seen["customer_segments"][0].segment_name == market_opportunity["customer_segments"][0]["segment_name"]
    assert seen["recommended_target_segment"].segment_name == (
        market_opportunity["recommended_target_segment"]["segment_name"]
    )
    assert response.json()["competitor_analysis_status"] == "partial"


def test_competitor_endpoint_returns_400_for_incomplete_idea(isolated_client):
    response = isolated_client.post(
        "/api/ideas/competitor-analysis",
        json={"extracted_details": {"startup_name": "X"}},
    )
    assert response.status_code == 400
    assert "incomplete" in response.json()["detail"].lower() or "empty" in response.json()["detail"].lower()


@pytest.mark.parametrize(
    ("exc_type", "message"),
    [
        (CompetitorResearchUnavailableError, "Tavily competitor failure"),
        (CompetitorAnalysisGenerationError, "Groq returned invalid competitor JSON."),
    ],
)
def test_competitor_endpoint_returns_502_on_service_failure(isolated_client, monkeypatch, exc_type, message):
    def _raise(**kwargs):
        raise exc_type(message)

    monkeypatch.setattr(idea_routes, "analyze_competitors", _raise)
    response = isolated_client.post(
        "/api/ideas/competitor-analysis",
        json={"extracted_details": EXTRACTED},
    )
    assert response.status_code == 502
    assert message in response.json()["detail"]
