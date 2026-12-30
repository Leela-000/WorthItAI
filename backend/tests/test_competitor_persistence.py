import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base
from models import (
    Idea,
    MarketOpportunityAnalysis,
    CompetitorAnalysis,
)
from routes import idea_routes


# ============================================================
# TEST DATABASE AND API FIXTURE
# ============================================================

@pytest.fixture
def test_environment():

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app = FastAPI()

    app.include_router(
        idea_routes.router,
        prefix="/api/ideas",
    )

    app.dependency_overrides[idea_routes.get_db] = override_get_db

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


# ============================================================
# TEST DATA HELPER
# ============================================================

def create_test_idea(session_factory):

    db = session_factory()

    idea = Idea(
        idea_text="An AI platform that helps students manage expenses.",
        startup_name="CampusSpend",
        industry="FinTech",
        problem="Students struggle to manage expenses.",
        solution="AI-powered expense tracking.",
        target_audience="College students",
        summary="An expense management platform for students.",
    )

    db.add(idea)
    db.commit()
    db.refresh(idea)

    idea_id = idea.id

    db.close()

    return idea_id


# ============================================================
# MOCK MARKET OPPORTUNITY RESULT
# ============================================================

class MockMarketOpportunityResult:

    status = "completed"

    def model_dump(self, mode=None):

        return {
            "status": "completed",
            "market_size": {
                "value": "Large",
            },
            "customer_segments": [],
            "recommended_target_segment": None,
            "sources": [],
        }


# ============================================================
# TEST 1: SUCCESSFUL COMPETITOR RERUN
# ============================================================

def test_successful_rerun_saves_new_analysis_and_get_returns_latest(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    old_result = {
        "status": "completed",
        "competitors": ["Old Competitor"],
    }

    db = session_factory()

    db.add(
        CompetitorAnalysis(
            idea_id=idea_id,
            status="completed",
            result_json=json.dumps(old_result),
        )
    )

    db.commit()
    db.close()

    new_result = {
        "status": "completed",
        "competitors": [
            "New Competitor A",
            "New Competitor B",
        ],
    }

    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        lambda **kwargs: new_result,
    )

    response = client.post(
        f"/api/ideas/{idea_id}/competitor-analysis"
    )

    assert response.status_code == 200
    assert response.json()["competitor_analysis"] == new_result

    db = session_factory()

    records = (
        db.query(CompetitorAnalysis)
        .filter(CompetitorAnalysis.idea_id == idea_id)
        .order_by(CompetitorAnalysis.id.asc())
        .all()
    )

    assert len(records) == 2
    assert json.loads(records[0].result_json) == old_result
    assert json.loads(records[1].result_json) == new_result

    db.close()

    get_response = client.get(
        f"/api/ideas/{idea_id}"
    )

    assert get_response.status_code == 200
    assert get_response.json()["competitor_analysis"] == new_result


# ============================================================
# TEST 2: FAILED RERUN PRESERVES PREVIOUS ANALYSIS
# ============================================================

def test_failed_rerun_preserves_previous_successful_analysis(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    previous_result = {
        "status": "completed",
        "competitors": ["Previously Verified Competitor"],
    }

    db = session_factory()

    db.add(
        CompetitorAnalysis(
            idea_id=idea_id,
            status="completed",
            result_json=json.dumps(previous_result),
        )
    )

    db.commit()
    db.close()

    def raise_competitor_error(**kwargs):

        raise idea_routes.CompetitorAnalysisError(
            "Competitor research failed"
        )

    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        raise_competitor_error,
    )

    response = client.post(
        f"/api/ideas/{idea_id}/competitor-analysis"
    )

    assert response.status_code == 502

    db = session_factory()

    records = (
        db.query(CompetitorAnalysis)
        .filter(CompetitorAnalysis.idea_id == idea_id)
        .all()
    )

    assert len(records) == 1
    assert json.loads(records[0].result_json) == previous_result

    db.close()


# ============================================================
# TEST 3: GET IDEA RETURNS LATEST COMPETITOR ANALYSIS
# ============================================================

def test_get_idea_returns_latest_competitor_analysis(
    test_environment,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    first_result = {
        "status": "completed",
        "competitors": ["Competitor One"],
    }

    latest_result = {
        "status": "completed",
        "competitors": ["Competitor Two"],
    }

    db = session_factory()

    db.add(
        CompetitorAnalysis(
            idea_id=idea_id,
            status="completed",
            result_json=json.dumps(first_result),
        )
    )

    db.add(
        CompetitorAnalysis(
            idea_id=idea_id,
            status="completed",
            result_json=json.dumps(latest_result),
        )
    )

    db.commit()
    db.close()

    response = client.get(
        f"/api/ideas/{idea_id}"
    )

    assert response.status_code == 200
    assert response.json()["competitor_analysis"] == latest_result
    assert response.json()["competitor_analysis_status"] == "completed"


# ============================================================
# TEST 4: NONEXISTENT IDEA RETURNS 404 ON COMPETITOR RERUN
# ============================================================

def test_rerun_returns_404_for_nonexistent_idea(
    test_environment,
):

    client, session_factory = test_environment

    response = client.post(
        "/api/ideas/99999/competitor-analysis"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Idea not found!"


# ============================================================
# TEST 5: GET ALL IDEAS
# ============================================================

def test_get_all_ideas_returns_saved_ideas(
    test_environment,
):

    client, session_factory = test_environment

    first_id = create_test_idea(session_factory)
    second_id = create_test_idea(session_factory)

    response = client.get("/api/ideas/")

    assert response.status_code == 200

    data = response.json()

    assert data["total_ideas"] == 2
    assert len(data["ideas"]) == 2

    # The API should return the latest idea first.
    assert data["ideas"][0]["id"] == second_id
    assert data["ideas"][1]["id"] == first_id

    assert data["ideas"][0]["startup_name"] == "CampusSpend"


# ============================================================
# TEST 6: GET NONEXISTENT IDEA
# ============================================================

def test_get_nonexistent_idea_returns_404(
    test_environment,
):

    client, session_factory = test_environment

    response = client.get("/api/ideas/99999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Idea not found!"


# ============================================================
# TEST 7: SUBMIT IDEA AND VERIFY DATABASE PERSISTENCE
# ============================================================

def test_submit_idea_saves_idea_and_analysis_records(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    extracted_details = {
        "startup_name": "CampusSpend",
        "industry": "FinTech",
        "problem": "Students struggle to manage expenses.",
        "solution": "AI-powered expense tracking.",
        "target_audience": "College students",
        "summary": "An expense management platform for students.",
    }

    market_analysis = {
        "market_insights": [],
        "existing_solutions": [],
        "research_signals": [],
    }

    competitor_result = {
        "status": "completed",
        "competitors": [
            {
                "name": "Example Competitor",
            }
        ],
    }

    monkeypatch.setattr(
        idea_routes,
        "extract_idea",
        lambda idea_text: extracted_details,
    )

    monkeypatch.setattr(
        idea_routes,
        "search_web",
        lambda query: [],
    )

    monkeypatch.setattr(
        idea_routes,
        "analyze_market",
        lambda extracted, results: market_analysis,
    )

    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        lambda **kwargs: MockMarketOpportunityResult(),
    )

    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        lambda **kwargs: competitor_result,
    )

    response = client.post(
        "/api/ideas/submit",
        json={
            "idea_text": (
                "An AI platform that helps college students "
                "manage their expenses."
            )
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "Idea submitted and analyzed successfully!"
    assert data["idea_id"] is not None
    assert data["extracted_details"]["startup_name"] == "CampusSpend"
    assert data["market_opportunity_status"] == "completed"
    assert data["competitor_analysis_status"] == "completed"

    idea_id = data["idea_id"]

    db = session_factory()

    saved_idea = (
        db.query(Idea)
        .filter(Idea.id == idea_id)
        .first()
    )

    assert saved_idea is not None
    assert saved_idea.startup_name == "CampusSpend"
    assert saved_idea.industry == "FinTech"

    saved_market_analysis = (
        db.query(MarketOpportunityAnalysis)
        .filter(MarketOpportunityAnalysis.idea_id == idea_id)
        .first()
    )

    assert saved_market_analysis is not None
    assert saved_market_analysis.status == "completed"

    saved_competitor_analysis = (
        db.query(CompetitorAnalysis)
        .filter(CompetitorAnalysis.idea_id == idea_id)
        .first()
    )

    assert saved_competitor_analysis is not None
    assert saved_competitor_analysis.status == "completed"

    assert (
        json.loads(saved_competitor_analysis.result_json)
        == competitor_result
    )

    db.close()
    # ============================================================
# TEST: ERROR PAYLOAD MUST NOT BE SAVED
# ============================================================

def test_error_payload_does_not_overwrite_previous_analysis(
    test_environment,
    monkeypatch,
):
    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    previous_result = {
        "status": "completed",
        "competitors": ["Previously Verified Competitor"],
    }

    db = session_factory()
    db.add(
        CompetitorAnalysis(
            idea_id=idea_id,
            status="completed",
            result_json=json.dumps(previous_result),
        )
    )
    db.commit()
    db.close()

    error_result = {
        "status": "error",
        "error": "Competitor research failed",
        "competitors": [],
    }

    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        lambda **kwargs: error_result,
    )

    response = client.post(
        f"/api/ideas/{idea_id}/competitor-analysis"
    )

    assert response.status_code == 502

    db = session_factory()

    records = (
        db.query(CompetitorAnalysis)
        .filter(CompetitorAnalysis.idea_id == idea_id)
        .all()
    )

    assert len(records) == 1
    assert json.loads(records[0].result_json) == previous_result

    db.close()