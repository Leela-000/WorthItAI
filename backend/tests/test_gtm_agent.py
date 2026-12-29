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
from agents.go_to_market_agent import (  # noqa: E402
    InvalidGTMInputError,
    generate_gtm_strategy,
)
from agents.web_search import TavilySearchError  # noqa: E402
from gtm_module import database as gtm_database  # noqa: E402
from gtm_module import routes as gtm_routes  # noqa: E402


def _pass1_payload():
    return {
        "market_positioning": {
            "product_positioning": "Real-time queue visibility for mid-sized Indian clinics.",
            "unique_value_proposition": "Zero-app WhatsApp queue updates that cut waiting-room chaos.",
            "customer_problem": "Patients endure uncertain clinic wait times and receptionists field constant calls.",
            "main_differentiators": ["WhatsApp-native flow", "No patient app download"],
            "competitive_positioning": "Lighter and faster to deploy than hospital EHR suites.",
            "brand_messaging": "Know your turn before you leave home.",
            "positioning_statement": "For busy urban clinics, MediQueue cuts walk-in chaos via WhatsApp queue alerts.",
        },
        "first_customer_acquisition": {
            "recommended_initial_segment": "Independent Urban Specialty Clinics",
            "ideal_early_adopter_profile": "2-5 doctor clinics with 60+ daily OPD visits.",
            "customer_characteristics": ["High daily walk-in volume", "Uses WhatsApp Business already"],
            "customer_pain_points": ["Crowded waiting rooms", "Missed follow-ups"],
            "why_target_first": "Fast owner decision-making without hospital IT committees.",
            "where_and_how_to_reach": ["Local medical association chapters", "Direct clinic walk-ins"],
            "initial_validation_approach": "Run a 14-day free queue pilot in 5 neighborhood clinics.",
        },
        "customer_acquisition_channels": [
            {
                "channel": "Direct Outreach & Clinic Pilots",
                "target_audience": "Clinic owners in Tier-1 neighborhoods",
                "suitability_reason": "Clinic doctors decide quickly when shown a live 2-minute demo.",
                "implementation_approach": "Visit 20 nearby specialty clinics with a WhatsApp demo link.",
                "expected_benefits": "Direct feedback and fast first 5 paying clinics.",
                "cost_level": "Low",
                "priority": "High",
                "success_metric": "Pilot-to-paid conversion rate",
            },
            {
                "channel": "Medical Association Partnerships",
                "target_audience": "City dental and pediatric clinic groups",
                "suitability_reason": "Trusted peer referrals matter strongly in healthcare.",
                "implementation_approach": "Co-host a short clinic workflow webinar.",
                "expected_benefits": "Batch onboarding across member clinics.",
                "cost_level": "Low",
                "priority": "Medium",
                "success_metric": "Qualified clinic demos booked",
            },
        ],
        "marketing_strategy": {
            "marketing_objectives": ["Onboard 10 pilot clinics in 60 days"],
            "core_messaging": "Cut front-desk phone interruptions with automated WhatsApp queue updates.",
            "content_themes": ["Reducing OPD waiting room stress", "Clinic no-show reduction"],
            "campaign_ideas": ["Before/after waiting time case study"],
            "customer_engagement_approach": "Weekly check-in with front-desk staff during pilot.",
            "initial_launch_campaign": "30-Day Zero-Chaos Waiting Room Challenge for 5 local clinics.",
            "marketing_priorities": ["Local clinic proof points", "Word-of-mouth referrals"],
        },
    }


def _pass2_payload():
    return {
        "launch_roadmap": {
            "pre_launch": {
                "phase_label": "Pre-Launch (Days 1-30)",
                "timeline": "Days 1-30",
                "objectives": ["Validate WhatsApp queue workflow"],
                "activities": ["Interview 10 clinic receptionists"],
                "tasks": ["Finalize WhatsApp Business template"],
                "deliverables": ["Working pilot queue link"],
                "priority": "High",
                "success_criteria": ["5 clinics agree to pilot"],
            },
            "launch": {
                "phase_label": "Launch (Days 31-60)",
                "timeline": "Days 31-60",
                "objectives": ["Convert initial pilots"],
                "activities": ["Onboard 5 clinics live"],
                "tasks": ["Collect patient wait-time feedback"],
                "deliverables": ["2 clinic case studies"],
                "priority": "High",
                "success_criteria": ["300+ patient bookings processed"],
            },
            "post_launch": {
                "phase_label": "Post-Launch (Days 61-90)",
                "timeline": "Days 61-90",
                "objectives": ["Scale via clinic referrals"],
                "activities": ["Launch referral incentive"],
                "tasks": ["Refine onboarding checklist"],
                "deliverables": ["Repeatable self-serve onboarding"],
                "priority": "Medium",
                "success_criteria": ["10 active paying clinics"],
            },
        },
        "budget_and_resources": {
            "budget_categories": [
                {
                    "category": "WhatsApp API & Messaging",
                    "suggested_allocation": "35% (planning estimate)",
                    "rationale": "Covers pilot appointment alerts.",
                }
            ],
            "human_resources": ["1 founder handling clinic onboarding"],
            "technical_resources": ["FastAPI backend + WhatsApp Business API"],
            "low_cost_alternatives": ["Manual CSV onboarding before EHR integration"],
            "assumptions": ["Bootstrapped pilot budget without paid ads"],
            "estimate_disclaimer": "Planning estimates and assumptions only; not verified market cost quotes.",
        },
        "kpis_and_measurement": [
            {
                "metric": "Customer Acquisition Cost (CAC)",
                "meaning": "Average sales & onboarding cost per new clinic.",
                "why_it_matters": "Ensures outreach stays sustainable.",
                "how_to_measure": "Total outreach spend / newly signed clinics.",
                "monitoring_frequency": "Monthly",
            },
            {
                "metric": "Patient Activation Rate",
                "meaning": "Share of booked patients checking live queue status.",
                "why_it_matters": "Shows real-world adoption of WhatsApp alerts.",
                "how_to_measure": "Queue link opens / total daily bookings.",
                "monitoring_frequency": "Weekly",
            },
        ],
        "risks_and_contingency": [
            {
                "category": "Customer Acquisition",
                "risk": "Clinic staff may revert to paper registers during busy hours.",
                "evidence_basis": "Assumption requiring validation",
                "mitigation_strategy": "Keep check-in under 10 seconds with one-click status toggle.",
                "contingency_action": "Assign an on-site onboarding helper for the first 3 days.",
            }
        ],
        "assumptions": ["Clinics already use smartphones at the reception desk."],
        "limitations": ["No direct EHR integration in initial pilot."],
    }


def _two_pass_mock(fail_pass2: bool = False):
    calls = {"n": 0}

    class _Completions:
        def create(self, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                body = json.dumps(_pass1_payload())
            else:
                if fail_pass2:
                    raise RuntimeError("Transient Pass 2 failure")
                body = json.dumps(_pass2_payload())
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=body))])

    return SimpleNamespace(chat=SimpleNamespace(completions=_Completions())), calls


@pytest.fixture()
def gtm_isolated_client(tmp_path):
    db_file = tmp_path / "test_gtm.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    gtm_database.Base.metadata.create_all(bind=engine)

    def override_gtm_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[gtm_routes.get_db] = override_gtm_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    gtm_database.Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_gtm_routes_registered_in_openapi():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json().get("paths", {})
        assert "/api/gtm/generate" in paths
        assert "/api/gtm/{idea_id}" in paths


def test_gtm_agent_reuses_existing_sources_without_tavily_and_works_without_optional_modules():
    mock_client, calls = _two_pass_mock()
    tavily_called = {"flag": False}

    def _fail_if_called(*args, **kwargs):
        tavily_called["flag"] = True
        raise AssertionError("Tavily should not be called when existing sources >= 2")

    res = generate_gtm_strategy(
        extracted_details={
            "startup_name": "MediQueue",
            "industry": "Healthcare IT",
            "problem": "Patients face uncertain clinic wait times.",
            "solution": "WhatsApp real-time clinic queue platform.",
            "target_audience": "Independent urban clinics in India",
            "summary": "Real-time WhatsApp clinic queue management.",
        },
        existing_sources=[
            {"title": "Clinic Scheduling Report", "url": "https://example.com/clinic-report", "content": "Demand rising."},
            {"title": "Healthcare WhatsApp Adoption", "url": "https://example.com/wa-health", "content": "Clinics use WhatsApp."},
        ],
        search_fn=_fail_if_called,
        llm_client=mock_client,
    )
    assert calls["n"] == 2
    assert tavily_called["flag"] is False
    assert res.status == "completed"
    assert res.used_additional_web_research is False
    assert len(res.sources) == 2
    assert len(res.customer_acquisition_channels) == 2
    assert res.launch_roadmap.pre_launch.timeline == "Days 1-30"
    assert len(res.kpis_and_measurement) == 2


def test_gtm_agent_queries_tavily_when_sources_sparse_and_handles_tavily_failure():
    mock_client, _ = _two_pass_mock()

    def _failing_tavily(*args, **kwargs):
        raise TavilySearchError("Tavily unavailable")

    res = generate_gtm_strategy(
        extracted_details={
            "startup_name": "MediQueue",
            "industry": "Healthcare IT",
            "problem": "Long clinic waits.",
            "solution": "WhatsApp queue alerts.",
            "target_audience": "Clinics",
            "summary": "Clinic queue tool.",
        },
        existing_sources=[],
        search_fn=_failing_tavily,
        llm_client=mock_client,
    )
    assert res.used_additional_web_research is True
    assert any("unavailable" in lim.lower() for lim in res.limitations)


def test_gtm_agent_handles_pass2_failure_as_partial():
    mock_client, _ = _two_pass_mock(fail_pass2=True)
    res = generate_gtm_strategy(
        extracted_details={
            "startup_name": "MediQueue",
            "industry": "Healthcare IT",
            "problem": "Long clinic waits.",
            "solution": "WhatsApp queue alerts.",
            "target_audience": "Clinics",
            "summary": "Clinic queue tool.",
        },
        existing_sources=[
            {"title": "S1", "url": "https://example.com/s1", "content": "Clinic stats."},
            {"title": "S2", "url": "https://example.com/s2", "content": "Patient demand."},
        ],
        llm_client=mock_client,
    )
    assert res.status == "partial"
    assert res.market_positioning.positioning_statement
    assert len(res.customer_acquisition_channels) == 2


def test_gtm_agent_rejects_incomplete_input():
    with pytest.raises(InvalidGTMInputError):
        generate_gtm_strategy(extracted_details={"startup_name": "OnlyName"})


def test_gtm_api_generate_persists_and_retrieves(gtm_isolated_client, monkeypatch):
    mock_client, _ = _two_pass_mock()
    monkeypatch.setattr(gtm_routes, "generate_gtm_strategy", lambda **kw: generate_gtm_strategy(llm_client=mock_client, **kw))

    bad = gtm_isolated_client.post("/api/gtm/generate", json={"extracted_details": {"startup_name": "Missing"}})
    assert bad.status_code == 400

    resp = gtm_isolated_client.post(
        "/api/gtm/generate",
        json={
            "idea_id": 42,
            "extracted_details": {
                "startup_name": "MediQueue",
                "industry": "Healthcare IT",
                "problem": "Long clinic waits.",
                "solution": "WhatsApp queue alerts.",
                "target_audience": "Clinics",
                "summary": "Clinic queue tool.",
            },
            "existing_sources": [
                {"title": "S1", "url": "https://example.com/s1", "content": "Clinic stats."},
                {"title": "S2", "url": "https://example.com/s2", "content": "Patient demand."},
            ],
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["idea_id"] == 42
    assert body["status"] == "completed"
    assert body["gtm_strategy"]["launch_roadmap"]["launch"]["timeline"] == "Days 31-60"

    get_resp = gtm_isolated_client.get("/api/gtm/42")
    assert get_resp.status_code == 200
    assert get_resp.json()["startup_name"] == "MediQueue"

    missing = gtm_isolated_client.get("/api/gtm/99999")
    assert missing.status_code == 404
