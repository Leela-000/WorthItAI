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
    CompetitorAnalysisResult,
    CompetitorProfile,
    ResearchSource,
    SwotRiskAnalysisResult,
)
from agents.swot_risk_analysis import (  # noqa: E402
    SwotAnalysisGenerationError,
    SwotResearchUnavailableError,
)
from tests.test_market_opportunity import (  # noqa: E402
    _make_fake_groq_client,
    _sample_sources,
    _valid_b2c_payload,
)
from agents.market_opportunity import analyze_market_opportunity  # noqa: E402


EXTRACTED = {
    "startup_name": "StudyFlow AI",
    "industry": "Education & Learning",
    "problem": "Students struggle with unstructured study.",
    "solution": "AI adaptive study planner.",
    "target_audience": "College STEM students",
    "summary": "AI adaptive study roadmap platform.",
}

COMPETITOR_URL = "https://www.coursera.org/articles/study-plans"


@pytest.fixture()
def isolated_client(tmp_path):
    db_file = tmp_path / "test_swot_api.db"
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


def _competitor_result():
    return CompetitorAnalysisResult(
        status="completed",
        competitors=[
            CompetitorProfile(
                name="Coursera",
                description="Coursera offers online courses students already use for self-paced study.",
                evidence_sources=[{"title": "Coursera study plans", "url": COMPETITOR_URL}],
            )
        ],
        sources=[
            ResearchSource(
                title="Coursera study plans",
                url=COMPETITOR_URL,
                content="Coursera offers online courses students use as a substitute for structured study plans.",
            )
        ],
    )


def _stub_submit(monkeypatch, market_opportunity_result, competitor_result, swot_fn):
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
    monkeypatch.setattr(idea_routes, "analyze_competitors", lambda **kwargs: competitor_result)
    monkeypatch.setattr(idea_routes, "analyze_swot_risk", swot_fn)


def test_swot_route_is_registered_before_idea_lookup():
    signatures = []
    for route in idea_routes.router.routes:
        signatures.append((getattr(route, "methods", set()), getattr(route, "path", "")))
    swot_index = signatures.index(({"POST"}, "/swot-risk-analysis"))
    competitor_index = signatures.index(({"POST"}, "/competitor-analysis"))
    idea_lookup_index = next(
        index
        for index, (methods, path) in enumerate(signatures)
        if "GET" in methods and path == "/{idea_id}"
    )
    assert competitor_index < idea_lookup_index
    assert swot_index < idea_lookup_index


def test_submit_passes_market_and_competitor_results_to_swot(isolated_client, monkeypatch):
    market_opportunity = _market_opportunity_result()
    competitor = _competitor_result()
    calls = []

    def _capture(**kwargs):
        calls.append(kwargs)
        return SwotRiskAnalysisResult(status="completed", limitations=["grounded in supplied sources"])

    _stub_submit(monkeypatch, market_opportunity, competitor, _capture)
    response = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert response.status_code == 200
    body = response.json()
    market_dump = market_opportunity.model_dump()
    competitor_dump = competitor.model_dump()
    assert len(calls) == 1
    assert calls[0]["market_opportunity"]["market_overview"]["industry"] == (
        market_dump["market_overview"]["industry"]
    )
    assert calls[0]["competitor_analysis"]["competitors"][0]["name"] == "Coursera"
    assert calls[0]["competitor_analysis"]["status"] == competitor_dump["status"]
    source_urls = {item["url"] for item in calls[0]["existing_sources"]}
    assert source_urls.issuperset({source["url"] for source in market_dump["sources"]})
    assert COMPETITOR_URL in source_urls
    assert calls[0]["existing_web_results"] == _sample_sources()[:2]
    assert calls[0]["extracted_details"]["idea_text"].startswith("An AI personalized")
    assert body["market_analysis"]["market_insights"] == [{"title": "preserved"}]
    assert body["market_opportunity_status"] == "completed"
    assert body["competitor_analysis_status"] == "completed"
    assert body["competitor_analysis"]["competitors"][0]["name"] == "Coursera"
    assert body["swot_risk_analysis_status"] == "completed"
    assert body["swot_risk_analysis"]["limitations"] == ["grounded in supplied sources"]
    assert body["swot_risk_analysis_error"] is None
    assert not hasattr(models, "SwotRiskAnalysis")


@pytest.mark.parametrize(
    ("exc_type", "message"),
    [
        (SwotResearchUnavailableError, "Tavily SWOT failure"),
        (SwotAnalysisGenerationError, "Groq returned invalid SWOT JSON."),
    ],
)
def test_submit_swot_failure_preserves_previous_results(isolated_client, monkeypatch, exc_type, message):
    market_opportunity = _market_opportunity_result()
    competitor = _competitor_result()

    def _raise(**kwargs):
        raise exc_type(message)

    _stub_submit(monkeypatch, market_opportunity, competitor, _raise)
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
    assert body["competitor_analysis"]["competitors"][0]["name"] == "Coursera"
    assert body["competitor_analysis_status"] == "completed"
    assert body["competitor_analysis_error"] is None
    assert body["swot_risk_analysis"] is None
    assert body["swot_risk_analysis_status"] == "error"
    assert message in body["swot_risk_analysis_error"]


def test_submit_unexpected_swot_failure_preserves_previous_results(isolated_client, monkeypatch):
    def _raise(**kwargs):
        raise RuntimeError("boom")

    _stub_submit(monkeypatch, _market_opportunity_result(), _competitor_result(), _raise)
    response = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["swot_risk_analysis"] is None
    assert body["swot_risk_analysis_status"] == "error"
    assert body["swot_risk_analysis_error"] == "SWOT and risk analysis encountered an unexpected error."
    assert body["market_opportunity_status"] == "completed"
    assert body["competitor_analysis_status"] == "completed"
    assert body["market_analysis"]["market_insights"] == [{"title": "preserved"}]


def test_swot_endpoint_returns_analysis_without_persistence(isolated_client, monkeypatch):
    monkeypatch.setattr(
        idea_routes,
        "analyze_swot_risk",
        lambda **kwargs: SwotRiskAnalysisResult(
            status="insufficient_data",
            limitations=["none verified"],
        ),
    )
    response = isolated_client.post(
        "/api/ideas/swot-risk-analysis",
        json={
            "idea_id": 99999,
            "extracted_details": EXTRACTED,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "SWOT and risk analysis completed successfully!"
    assert body["idea_id"] == 99999
    assert body["swot_risk_analysis_status"] == "insufficient_data"
    assert body["swot_risk_analysis"]["limitations"] == ["none verified"]
    assert body["error"] is None
    missing = isolated_client.get("/api/ideas/99999")
    assert missing.status_code == 404
    assert not hasattr(models, "SwotRiskAnalysis")


def test_swot_endpoint_accepts_market_and_competitor_payloads(isolated_client, monkeypatch):
    market_opportunity = _market_opportunity_result().model_dump()
    competitor = _competitor_result().model_dump()
    seen = {}

    def _capture(**kwargs):
        seen.update(kwargs)
        return SwotRiskAnalysisResult(status="partial")

    monkeypatch.setattr(idea_routes, "analyze_swot_risk", _capture)
    response = isolated_client.post(
        "/api/ideas/swot-risk-analysis",
        json={
            "extracted_details": EXTRACTED,
            "market_opportunity": market_opportunity,
            "competitor_analysis": competitor,
            "existing_sources": market_opportunity["sources"],
            "existing_web_results": _sample_sources()[:2],
        },
    )
    assert response.status_code == 200, response.text
    assert seen["market_opportunity"].market_overview.industry == (
        market_opportunity["market_overview"]["industry"]
    )
    assert seen["competitor_analysis"].competitors[0].name == "Coursera"
    assert seen["existing_sources"][0]["url"] == market_opportunity["sources"][0]["url"]
    assert response.json()["swot_risk_analysis_status"] == "partial"


def test_swot_endpoint_returns_400_for_incomplete_idea(isolated_client):
    response = isolated_client.post(
        "/api/ideas/swot-risk-analysis",
        json={"extracted_details": {"startup_name": "X"}},
    )
    assert response.status_code == 400
    detail = response.json()["detail"].lower()
    assert "incomplete" in detail or "empty" in detail


@pytest.mark.parametrize(
    ("exc_type", "message"),
    [
        (SwotResearchUnavailableError, "Tavily SWOT failure"),
        (SwotAnalysisGenerationError, "Groq returned invalid SWOT JSON."),
    ],
)
def test_swot_endpoint_returns_502_on_service_failure(isolated_client, monkeypatch, exc_type, message):
    def _raise(**kwargs):
        raise exc_type(message)

    monkeypatch.setattr(idea_routes, "analyze_swot_risk", _raise)
    response = isolated_client.post(
        "/api/ideas/swot-risk-analysis",
        json={"extracted_details": EXTRACTED},
    )
    assert response.status_code == 502
    assert message in response.json()["detail"]


def test_swot_endpoint_unexpected_failure_returns_generic_502(isolated_client, monkeypatch):
    def _raise(**kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(idea_routes, "analyze_swot_risk", _raise)
    response = isolated_client.post(
        "/api/ideas/swot-risk-analysis",
        json={"extracted_details": EXTRACTED},
    )
    assert response.status_code == 502
    assert response.json()["detail"] == "SWOT and risk analysis failed unexpectedly."
