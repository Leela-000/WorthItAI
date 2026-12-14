import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import Base
from models import Idea, MarketOpportunityAnalysis
from schemas import MarketOpportunityResult
from routes import idea_routes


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


def create_test_idea(session_factory):

    db = session_factory()

    idea = Idea(
        idea_text="AI expense management for college students.",
        startup_name="CampusSpend",
        industry="FinTech",
        problem="Students struggle to manage expenses.",
        solution="AI-powered expense tracking.",
        target_audience="College students",
        summary="An expense management platform.",
    )

    db.add(idea)
    db.commit()
    db.refresh(idea)

    idea_id = idea.id
    db.close()

    return idea_id


def valid_request_payload(idea_id=None):

    return {
        "idea_id": idea_id,
        "extracted_details": {
            "startup_name": "CampusSpend",
            "industry": "FinTech",
            "problem": "Students struggle to manage expenses.",
            "solution": "AI-powered expense tracking.",
            "target_audience": "College students",
            "summary": "An expense management platform.",
        },
        "existing_web_results": [],
    }


def test_market_opportunity_success_saves_analysis(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    result = MarketOpportunityResult(status="completed")

    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        lambda **kwargs: result,
    )

    response = client.post(
        "/api/ideas/market-opportunity",
        json=valid_request_payload(idea_id),
    )

    assert response.status_code == 200

    data = response.json()

    assert data["idea_id"] == idea_id
    assert data["market_opportunity_status"] == "completed"
    assert data["market_opportunity"]["status"] == "completed"

    db = session_factory()

    saved = (
        db.query(MarketOpportunityAnalysis)
        .filter(MarketOpportunityAnalysis.idea_id == idea_id)
        .first()
    )

    assert saved is not None
    assert saved.status == "completed"
    assert json.loads(saved.result_json)["status"] == "completed"

    db.close()


def test_invalid_idea_input_returns_400(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    def raise_invalid_input(**kwargs):

        raise idea_routes.InvalidIdeaInputError(
            "Startup idea details are insufficient."
        )

    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        raise_invalid_input,
    )

    response = client.post(
        "/api/ideas/market-opportunity",
        json=valid_request_payload(idea_id),
    )

    assert response.status_code == 400

    assert (
        response.json()["detail"]
        == "Startup idea details are insufficient."
    )

    db = session_factory()

    records = (
        db.query(MarketOpportunityAnalysis)
        .filter(MarketOpportunityAnalysis.idea_id == idea_id)
        .all()
    )

    assert len(records) == 0

    db.close()


@pytest.mark.parametrize(
    "exception_class",
    [
        "MarketResearchUnavailableError",
        "MarketAnalysisGenerationError",
    ],
)
def test_market_opportunity_failure_saves_error_record(
    test_environment,
    monkeypatch,
    exception_class,
):

    client, session_factory = test_environment

    idea_id = create_test_idea(session_factory)

    error_class = getattr(
        idea_routes,
        exception_class,
    )

    def raise_analysis_error(**kwargs):

        raise error_class("Market analysis failed.")

    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        raise_analysis_error,
    )

    response = client.post(
        "/api/ideas/market-opportunity",
        json=valid_request_payload(idea_id),
    )

    assert response.status_code == 502
    assert response.json()["detail"] == "Market analysis failed."

    db = session_factory()

    saved = (
        db.query(MarketOpportunityAnalysis)
        .filter(MarketOpportunityAnalysis.idea_id == idea_id)
        .first()
    )

    assert saved is not None
    assert saved.status == "error"
    assert saved.error_message == "Market analysis failed."

    db.close()


def test_unexpected_market_opportunity_error_returns_502(
    test_environment,
    monkeypatch,
):

    client, session_factory = test_environment

    def raise_unexpected_error(**kwargs):

        raise RuntimeError("Unexpected internal failure.")

    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        raise_unexpected_error,
    )

    response = client.post(
        "/api/ideas/market-opportunity",
        json=valid_request_payload(),
    )

    assert response.status_code == 502

    assert (
        response.json()["detail"]
        == "Market opportunity analysis failed unexpectedly."
    )