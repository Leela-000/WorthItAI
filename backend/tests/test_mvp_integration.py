import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app  # noqa: E402
from agents import mvp_feature_recommendation  # noqa: E402
from mvp_module import database as mvp_database  # noqa: E402
from mvp_module import routes as mvp_routes  # noqa: E402


def _sample_mvp_output():
    return {
        "status": "completed",
        "startup_name": "DormBudget",
        "industry": "FinTech",
        "mvp_objective": "Help hostel students split bills and track monthly spend.",
        "core_problem": "Students overspend and lose track of shared hostel bills.",
        "value_proposition": "Fast bill splitting with AI spending alerts.",
        "target_customer": "Hostel-resident college students",
        "features": [
            {
                "feature_name": "Shared Hostel Bill Split",
                "description": "Split rent, Wi-Fi, and groceries across roommates.",
                "category": "Core",
                "priority": "Must-have",
                "customer_value": "Eliminates manual calculation conflicts.",
                "reason": "Core pain point identified in student segment.",
                "estimated_complexity": "Low",
                "mvp_inclusion": True,
                "differentiation_value": "Tailored to hostel cycles.",
                "implementation_considerations": "Store group balances in SQLite.",
            },
            {
                "feature_name": "Monthly Budget Tracker",
                "description": "Categorize daily student expenses.",
                "category": "Core",
                "priority": "Must-have",
                "customer_value": "Clear monthly spending visibility.",
                "reason": "Foundational tracking workflow.",
                "estimated_complexity": "Low",
                "mvp_inclusion": True,
                "differentiation_value": "Simple student categories.",
                "implementation_considerations": "Lightweight expense entry form.",
            },
            {
                "feature_name": "AI Overspend Alerts",
                "description": "Warn students before weekly food budget runs out.",
                "category": "AI",
                "priority": "Should-have",
                "customer_value": "Prevents end-of-month shortfalls.",
                "reason": "Addresses lack of proactive guidance.",
                "estimated_complexity": "Medium",
                "mvp_inclusion": True,
                "differentiation_value": "Proactive budget pacing.",
                "implementation_considerations": "Rule-based threshold + LLM summary.",
            },
            {
                "feature_name": "UPI Payment Reminder Links",
                "description": "Send one-tap settlement reminders.",
                "category": "Payments",
                "priority": "Should-have",
                "customer_value": "Faster roommate settlements.",
                "reason": "Reduces awkward follow-ups.",
                "estimated_complexity": "Medium",
                "mvp_inclusion": False,
                "differentiation_value": "Deep-linked payment nudges.",
                "implementation_considerations": "Phase 2 UPI intent URLs.",
            },
            {
                "feature_name": "Receipt OCR Scanner",
                "description": "Scan mess and grocery receipts automatically.",
                "category": "Automation",
                "priority": "Nice-to-have",
                "customer_value": "Saves manual typing.",
                "reason": "Useful expansion once core adoption is proven.",
                "estimated_complexity": "High",
                "mvp_inclusion": False,
                "differentiation_value": "Faster group bill capture.",
                "implementation_considerations": "Phase 3 OCR pipeline.",
            },
        ],
        "prioritization_summary": "Prioritizes bill splitting, core tracking, and alerts first.",
        "excluded_features": [
            {"feature_name": "Automated Bank Sync", "reason": "Requires regulated account aggregator setup."}
        ],
        "development_roadmap": {
            "phase_1": {
                "name": "Core MVP",
                "description": "Launch core splitting and tracking.",
                "features": [
                    "Shared Hostel Bill Split",
                    "Monthly Budget Tracker",
                    "AI Overspend Alerts",
                ],
            },
            "phase_2": {
                "name": "Improvement",
                "description": "Add settlement reminders.",
                "features": ["UPI Payment Reminder Links"],
            },
            "phase_3": {
                "name": "Expansion",
                "description": "Automate receipt scanning.",
                "features": ["Receipt OCR Scanner"],
            },
        },
        "customer_validation_plan": {
            "target_testers": ["20 hostel roommates"],
            "testing_activities": ["2-week shared bill pilot"],
            "feedback_to_collect": ["Weekly active splits"],
            "success_indicators": ["70% weekly retention"],
        },
        "assumptions": ["Students will log cash/UPI expenses manually in v1."],
        "limitations": ["No direct bank sync in MVP."],
        "dependencies": ["FastAPI backend and SQLite storage"],
    }


@pytest.fixture()
def mvp_isolated_client(tmp_path):
    db_file = tmp_path / "test_mvp.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    mvp_database.Base.metadata.create_all(bind=test_engine)

    def override_mvp_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[mvp_routes.get_db] = override_mvp_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    mvp_database.Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def test_mvp_routes_registered_in_openapi():
    with TestClient(app) as client:
        openapi = client.get("/openapi.json").json()
        paths = openapi.get("paths", {})
        assert "/api/mvp/recommendations" in paths
        assert "post" in paths["/api/mvp/recommendations"]
        assert "get" in paths["/api/mvp/recommendations"]
        assert "/api/mvp/recommendations/{recommendation_id}" in paths


def test_mvp_request_validation_returns_400_with_missing_fields(mvp_isolated_client):
    resp = mvp_isolated_client.post(
        "/api/mvp/recommendations",
        json={"extracted_details": {"startup_name": "OnlyName"}},
    )
    assert resp.status_code == 400
    detail = resp.json()["detail"]
    assert detail["message"] == "Startup idea details are incomplete."
    assert "problem" in detail["missing_fields"]
    assert "solution" in detail["missing_fields"]


def test_mvp_agent_summarizes_context_and_parses_fenced_json(monkeypatch):
    fenced = f"```json\n{json.dumps(_sample_mvp_output())}\n```"
    captured = {}

    class _Completions:
        def create(self, **kwargs):
            captured.update(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=fenced))])

    monkeypatch.setattr(mvp_feature_recommendation, "client", SimpleNamespace(chat=SimpleNamespace(completions=_Completions())))

    res = mvp_feature_recommendation.recommend_mvp_features(
        extracted_details={
            "startup_name": "DormBudget",
            "industry": "FinTech",
            "problem": "Hostel bill chaos",
            "solution": "Student budgeting app",
            "target_audience": "College students",
            "summary": "Budgeting app for college hostels",
        },
        market_opportunity={"sources": [{"url": "https://huge-unused.example.com", "content": "x" * 2000}], "market_overview": {"market_category": "Student Apps"}},
        competitor_analysis={"competitors": [{"company": "Splitwise", "competitor_type": "Direct", "features": ["Bill split"]}]},
    )
    assert res["status"] == "completed"
    assert len(res["features"]) == 5
    assert "huge-unused.example.com" not in captured["messages"][1]["content"]


def test_mvp_generate_persists_and_retrieves(mvp_isolated_client, monkeypatch):
    monkeypatch.setattr(mvp_routes, "recommend_mvp_features", lambda **kwargs: _sample_mvp_output())

    post_resp = mvp_isolated_client.post(
        "/api/mvp/recommendations",
        json={
            "extracted_details": {
                "startup_name": "DormBudget",
                "industry": "FinTech",
                "problem": "Hostel bill chaos",
                "solution": "Student budgeting app",
                "target_audience": "College students",
                "summary": "Budgeting app for college hostels",
            }
        },
    )
    assert post_resp.status_code == 200
    body = post_resp.json()
    rec_id = body["id"]
    assert body["status"] == "completed"
    assert body["recommendation_result"]["startup_name"] == "DormBudget"

    list_resp = mvp_isolated_client.get("/api/mvp/recommendations")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["id"] == rec_id

    get_resp = mvp_isolated_client.get(f"/api/mvp/recommendations/{rec_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["recommendation_result"]["features"][0]["feature_name"] == "Shared Hostel Bill Split"
