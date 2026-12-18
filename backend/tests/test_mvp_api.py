import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from mvp_module.main import app
from mvp_module.database import Base, get_db
from mvp_module.models import MVPRecommendation

import mvp_module.routes as mvp_routes


# --------------------------------------------------
# 1. TEST DATABASE CONFIGURATION
# --------------------------------------------------

@pytest.fixture
def test_db():

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool
    )

    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    yield TestingSessionLocal

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


# --------------------------------------------------
# 2. FASTAPI TEST CLIENT
# --------------------------------------------------

@pytest.fixture
def client(test_db):

    def override_get_db():

        db = test_db()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


# --------------------------------------------------
# 3. SAMPLE STARTUP IDEA
# --------------------------------------------------

@pytest.fixture
def sample_payload():

    return {
        "extracted_details": {
            "startup_name": "CampusSpend",
            "industry": "FinTech",
            "idea_text": "An AI-powered expense management platform for college students.",
            "summary": "A financial management application for students.",
            "problem": "Students struggle to track daily expenses.",
            "solution": "An application that tracks spending and creates budgets.",
            "target_customer": "College students living in hostels",
            "business_model": "Freemium subscription model"
        },
        "customer_segments": [
            "College students",
            "Hostel students"
        ],
        "recommended_target_segment": "College students living in hostels",
        "market_opportunity": {},
        "market_demand": {},
        "competitor_analysis": {}
    }


# --------------------------------------------------
# 4. MOCK AI RESPONSE
# --------------------------------------------------

@pytest.fixture
def mock_ai_response():

    return {
        "status": "completed",
        "startup_name": "CampusSpend",
        "industry": "FinTech",
        "mvp_objective": "Help students manage their expenses.",
        "features": [
            {
                "feature_name": f"Feature {i}",
                "priority": "Must-have"
            }
            for i in range(1, 6)
        ]
    }


# --------------------------------------------------
# 5. POST ENDPOINT TESTS
# --------------------------------------------------

def test_create_recommendation_success(
    client,
    sample_payload,
    mock_ai_response,
    monkeypatch
):

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        lambda **kwargs: mock_ai_response
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    assert response.status_code == 200

    data = response.json()

    assert data["message"] == "MVP recommendations generated successfully."
    assert data["startup_name"] == "CampusSpend"
    assert data["industry"] == "FinTech"
    assert data["status"] == "completed"
    assert data["recommendation_result"] == mock_ai_response
    assert data["id"] is not None


def test_recommendation_saved_in_database(
    client,
    test_db,
    sample_payload,
    mock_ai_response,
    monkeypatch
):

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        lambda **kwargs: mock_ai_response
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    recommendation_id = response.json()["id"]

    db = test_db()

    try:
        record = db.query(MVPRecommendation).filter(
            MVPRecommendation.id == recommendation_id
        ).first()

        assert record is not None
        assert record.startup_name == "CampusSpend"
        assert record.industry == "FinTech"
        assert record.status == "completed"
        assert record.recommendation_result == mock_ai_response

    finally:
        db.close()


def test_empty_startup_details(client):

    response = client.post(
        "/api/mvp/recommendations",
        json={
            "extracted_details": {}
        }
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (
        "Startup idea details cannot be empty."
    )


def test_invalid_request_body(client):

    response = client.post(
        "/api/mvp/recommendations",
        json={}
    )

    assert response.status_code == 422


def test_ai_validation_failure(
    client,
    sample_payload,
    monkeypatch
):

    def mock_failure(**kwargs):
        raise ValueError("AI response validation failed.")

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        mock_failure
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    assert response.status_code == 422

    assert "AI response validation failed." in (
        response.json()["detail"]
    )


def test_ai_runtime_failure(
    client,
    sample_payload,
    monkeypatch
):

    def mock_failure(**kwargs):
        raise RuntimeError("Groq service unavailable.")

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        mock_failure
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    assert response.status_code == 422

    assert "Groq service unavailable." in (
        response.json()["detail"]
    )


def test_unexpected_error_returns_500_without_exposing_details(
    client,
    sample_payload,
    monkeypatch
):

    def mock_failure(**kwargs):
        raise Exception("Sensitive internal database information.")

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        mock_failure
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    assert response.status_code == 500

    data = response.json()

    assert data["detail"] == (
        "An internal error occurred while generating MVP "
        "recommendations. Please try again later."
    )

    assert "Sensitive internal database information." not in (
        response.text
    )


def test_database_commit_failure_rolls_back_transaction(
    client,
    test_db,
    sample_payload,
    mock_ai_response,
    monkeypatch
):

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        lambda **kwargs: mock_ai_response
    )

    def mock_commit_failure(self):
        raise Exception("Sensitive database connection details.")

    monkeypatch.setattr(
        Session,
        "commit",
        mock_commit_failure
    )

    response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    assert response.status_code == 500

    assert "Sensitive database connection details." not in (
        response.text
    )

    db = test_db()

    try:
        records = db.query(MVPRecommendation).all()

        assert len(records) == 0

    finally:
        db.close()


# --------------------------------------------------
# 6. GET ENDPOINT TESTS
# --------------------------------------------------

def test_get_all_recommendations(
    client,
    sample_payload,
    mock_ai_response,
    monkeypatch
):

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        lambda **kwargs: mock_ai_response
    )

    client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    response = client.get(
        "/api/mvp/recommendations"
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["startup_name"] == "CampusSpend"
    assert data[0]["industry"] == "FinTech"
    assert data[0]["status"] == "completed"


def test_get_recommendation_by_id(
    client,
    sample_payload,
    mock_ai_response,
    monkeypatch
):

    monkeypatch.setattr(
        mvp_routes,
        "recommend_mvp_features",
        lambda **kwargs: mock_ai_response
    )

    post_response = client.post(
        "/api/mvp/recommendations",
        json=sample_payload
    )

    recommendation_id = post_response.json()["id"]

    response = client.get(
        f"/api/mvp/recommendations/{recommendation_id}"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == recommendation_id
    assert data["startup_name"] == "CampusSpend"
    assert data["status"] == "completed"
    assert data["extracted_details"]["startup_name"] == "CampusSpend"
    assert data["recommendation_result"] == mock_ai_response


def test_get_nonexistent_recommendation(client):

    response = client.get(
        "/api/mvp/recommendations/9999"
    )

    assert response.status_code == 404

    assert response.json()["detail"] == (
        "MVP recommendation not found."
    )