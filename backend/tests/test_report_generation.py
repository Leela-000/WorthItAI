import io
import sqlite3
import json
import sys
from pathlib import Path

import pdfplumber
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from agents.report_generation_agent import (  # noqa: E402
    InvalidReportInputError,
    generate_validation_report,
)
from main import app  # noqa: E402
from report_module import database as report_db, routes as report_routes  # noqa: E402
from report_module.pdf_generator import render_validation_report_pdf  # noqa: E402


FULL_IDEA = {
    "startup_name": "MedQueue AI",
    "industry": "HealthTech",
    "problem": "Patients face unpredictable clinic waiting times.",
    "solution": "Real-time AI queue estimation and SMS alerts for outpatient clinics.",
    "target_audience": "Independent outpatient clinics in urban India",
    "summary": "AI-powered queue management reducing outpatient clinic wait anxiety.",
}

FULL_MARKET = {
    "status": "completed",
    "market_overview": {
        "industry": "HealthTech",
        "market_category": "Clinic Queue Management SaaS",
        "geographic_scope": "India",
        "current_market_conditions": "Rapid digitization of outpatient clinics drives SaaS adoption.",
    },
    "market_demand": {
        "demand_summary": "Clinics report strong demand for wait-time transparency.",
        "demand_drivers": ["Rising outpatient visits", "Smartphone adoption"],
        "adoption_barriers": ["Staff retraining effort"],
    },
    "market_size": {
        "tam": {"value": 1200000000, "display_value": "$1.2\u202fB", "unit": "USD", "currency": "USD", "geographic_scope": "Global", "evidence_status": "supported", "estimation_type": "directly_reported", "source_url": "https://example.org/health-tam"},
        "sam": {"value": 300000000, "display_value": "$300 M", "unit": "USD", "currency": "USD", "geographic_scope": "India", "evidence_status": "estimated", "estimation_type": "estimated", "assumptions": "25% serviceable regional share."},
        "som": {"value": 15000000, "display_value": "$15 M", "unit": "USD", "currency": "USD", "geographic_scope": "Tier-1 Cities", "evidence_status": "estimated", "estimation_type": "estimated", "assumptions": "5% obtainable in 3 years."},
        "currency": "USD",
        "evidence_status": "partial",
        "explanation": "TAM is source-backed; SAM and SOM are modeled estimates.",
    },
    "customer_segments": [
        {
            "segment_name": "Multi-doctor Clinics",
            "business_model_type": "B2B",
            "segment_description": "Urban clinics with 3-10 physicians.",
            "needs": ["Live queue dashboard", "Reduced front-desk congestion"],
            "estimated_attractiveness": "High",
            "willingness_to_pay": {"assessment": "Moderate monthly SaaS budget"},
        },
        {
            "segment_name": "Solo Practices",
            "business_model_type": "B2B",
            "segment_description": "Single-physician neighborhood clinics.",
            "needs": ["Simple SMS alerts"],
            "estimated_attractiveness": "Medium",
            "willingness_to_pay": {"assessment": "Price-sensitive"},
        },
    ],
    "recommended_target_segment": {
        "segment_name": "Multi-doctor Clinics",
        "rationale": "Highest wait-time complexity and budget fit.",
    },
    "market_trends": [
        {
            "title": "Digital Front Door Adoption",
            "category": "technology_change",
            "description": "Outpatient clinics increasingly adopt mobile check-in tools.",
            "impact": "positive",
        }
    ],
    "sources": [
        {"title": "Global Clinic SaaS Report", "url": "https://example.org/health-tam", "content": "Market reaches $1.2B globally."},
        {"title": "Duplicate URL Entry", "url": "https://www.example.org/health-tam/", "content": "Duplicate source should merge."},
    ],
}

FULL_COMPETITOR = {
    "status": "completed",
    "competitors": [
        {
            "company": "Qless",
            "competitor_type": "Direct",
            "description": "Queue management software for healthcare and retail.",
            "target_customers": "Large clinics",
            "strengths": ["Mature SMS workflow"],
            "weaknesses": ["Complex enterprise setup"],
            "source_urls": ["https://example.org/qless-review"],
        },
        {
            "company": "TokenBook",
            "competitor_type": "Indirect",
            "description": "Appointment slot booking directory.",
            "target_customers": "Solo doctors",
            "strengths": ["Consumer discovery"],
            "weaknesses": ["No live delay prediction"],
            "source_urls": ["https://example.org/tokenbook"],
        },
    ],
    "market_gaps": [{"gap": "Accurate live wait-time predictions for walk-in clinics"}],
    "differentiation_opportunities": [{"opportunity": "Zero-hardware setup with SMS fallback"}],
    "sources": [
        {"title": "Qless Review", "url": "https://example.org/qless-review", "content": "Qless serves large enterprise clinics."},
    ],
}

FULL_SWOT = {
    "status": "completed",
    "strengths": [{"finding": "Low-friction SMS alerts require no patient app install"}],
    "weaknesses": [{"finding": "Dependence on clinic staff updating check-ins"}],
    "opportunities": [{"finding": "Rising outpatient digital adoption in urban India"}],
    "threats": [{"finding": "Established appointment platforms adding queue tools"}],
    "risks": [
        {"risk": "Low staff compliance with digital check-in", "category": "operational", "severity": "High", "impact": "High", "mitigation": "Provide one-tap receptionist board."},
        {"risk": "Slow clinic sales cycles", "category": "market", "severity": "Medium", "impact": "Medium", "mitigation": "Run 30-day free pilot."},
    ],
}

FULL_MVP = {
    "recommendation_result": {
        "status": "completed",
        "mvp_objective": "Cut perceived clinic wait frustration in 30-day pilot.",
        "features": [
            {"feature_name": "Live Queue Board", "description": "Shows real-time token order.", "priority": "Must-have", "customer_value": "Reduces counter inquiries."},
            {"feature_name": "SMS Turn Alerts", "description": "Notifies patients 15 min before turn.", "priority": "Must-have", "customer_value": "Patients wait remotely."},
            {"feature_name": "Wait Analytics", "description": "Weekly bottleneck summary.", "priority": "Should-have", "customer_value": "Helps schedule doctors."},
        ],
        "excluded_features": [{"feature_name": "Telemedicine video", "reason": "Out of scope for MVP"}],
    }
}

FULL_GTM = {
    "gtm_strategy": {
        "status": "completed",
        "market_positioning": {"positioning_statement": "For multi-doctor clinics, MedQueue AI eliminates crowded waiting rooms via SMS-first live ETA updates."},
        "first_customer_acquisition": {
            "recommended_initial_segment": "Multi-doctor Clinics",
            "where_and_how_to_reach": ["Direct clinic visits", "Local medical association demos"],
        },
        "customer_acquisition_channels": [
            {"channel": "Direct Outreach", "target_audience": "Clinic admins", "implementation_approach": "Offer 14-day pilot.", "priority": "High", "cost_level": "Low"},
        ],
        "launch_roadmap": {
            "pre_launch": {"phase_label": "Pre-Launch", "timeline": "Weeks 1-4", "objectives": ["Pilot with 3 clinics"]},
            "launch": {"phase_label": "Launch", "timeline": "Weeks 5-8", "objectives": ["Expand to 15 clinics"]},
        },
    }
}


def test_full_report_deduplicates_urls_builds_real_charts_and_valid_pdf():
    report = generate_validation_report(
        extracted_details=FULL_IDEA,
        market_opportunity=FULL_MARKET,
        competitor_analysis=FULL_COMPETITOR,
        swot_risk_analysis=FULL_SWOT,
        mvp_recommendation=FULL_MVP,
        gtm_strategy=FULL_GTM,
    )

    assert report.status == "completed"
    assert report.unavailable_sections == []
    # Deduplicated https://example.org/health-tam vs https://www.example.org/health-tam/
    health_urls = [r.url for r in report.research_resources if "health-tam" in r.url]
    assert len(health_urls) == 1
    assert len(report.charts) == 4  # TAM/SAM/SOM, Competitors, Risks, MVP Priorities

    pdf_bytes = render_validation_report_pdf(report)
    assert pdf_bytes.startswith(b"%PDF")
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        assert len(pdf.pages) >= 3
        full_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        assert "MedQueue AI" in full_text
        assert "Executive Summary" in full_text
        assert "Research Resources" in full_text
        assert "$1.2 B" in full_text  # \u202f normalized cleanly!
        assert "Page 2 of" in full_text


def test_report_when_swot_rate_limited_and_modules_missing():
    report = generate_validation_report(
        extracted_details=FULL_IDEA,
        market_opportunity={
            "status": "partial",
            "market_overview": {"industry": "HealthTech"},
            "market_demand": {"demand_summary": "Qualitative demand signals only."},
            "market_size": {"evidence_status": "insufficient_data", "explanation": "Insufficient data."},
            "customer_segments": [],
            "sources": [],
        },
        swot_risk_analysis=None,
        swot_risk_analysis_status="error",
        swot_risk_analysis_error="Error code: 429 org_SECRET tokens per day limit 200000",
    )

    assert report.status == "partial"
    assert report.swot_analysis.status == "rate_limited"
    assert "org_SECRET" not in (report.swot_analysis.unavailable_reason or "")
    assert "usage limit" in (report.swot_analysis.unavailable_reason or "").lower()
    assert report.charts == []  # NO fake charts for qualitative-only / missing data!
    assert report.research_resources == []  # NO fake URLs!
    assert "SWOT & Risk Analysis" in report.unavailable_sections
    assert "MVP Feature Recommendations" in report.unavailable_sections
    assert "Go-To-Market Strategy" in report.unavailable_sections

    pdf_bytes = render_validation_report_pdf(report)
    assert pdf_bytes.startswith(b"%PDF")


def test_report_invalid_input_raises():
    with pytest.raises(InvalidReportInputError):
        generate_validation_report(extracted_details={})


def test_report_api_generate_download_and_regenerate(tmp_path, monkeypatch):
    monkeypatch.setattr(report_routes, "GENERATED_REPORTS_DIR", tmp_path)
    from report_module import pdf_generator as pdf_gen
    monkeypatch.setattr(pdf_gen, "GENERATED_REPORTS_DIR", tmp_path)
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    report_db.Base.metadata.create_all(bind=engine)
    TestSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[report_routes.get_db] = _override
    try:
        with TestClient(app) as client:
            bad = client.post("/api/reports/generate", json={"extracted_details": {}})
            assert bad.status_code == 400

            payload = {
                "extracted_details": FULL_IDEA,
                "market_opportunity": FULL_MARKET,
                "competitor_analysis": FULL_COMPETITOR,
                "swot_risk_analysis": FULL_SWOT,
                "mvp_recommendation": FULL_MVP,
                "gtm_strategy": FULL_GTM,
            }
            r1 = client.post("/api/reports/generate", json=payload)
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["pdf_download_url"].endswith("/pdf")

            dl = client.get(d1["pdf_download_url"])
            assert dl.status_code == 200
            assert dl.headers["content-type"] == "application/pdf"
            assert dl.content.startswith(b"%PDF")

            # Regenerating a second time succeeds cleanly
            r2 = client.post("/api/reports/generate", json=payload)
            assert r2.status_code == 200
            assert r2.json()["report_id"] != d1["report_id"]
    finally:
        app.dependency_overrides.pop(report_routes.get_db, None)


def test_real_saved_idea_pdf_generation_from_local_sqlite():
    worthit_db = BACKEND_DIR / "worthit.db"
    if not worthit_db.is_file():
        pytest.skip("No local worthit.db present.")

    conn = sqlite3.connect(str(worthit_db))
    idea_row = conn.execute(
        "SELECT id, startup_name, industry, problem, solution, target_audience, summary, idea_text FROM ideas ORDER BY id DESC LIMIT 1"
    ).fetchone()
    if not idea_row:
        conn.close()
        pytest.skip("No saved ideas in worthit.db.")
    idea_id = idea_row[0]
    extracted = dict(zip(["id", "startup_name", "industry", "problem", "solution", "target_audience", "summary", "idea_text"], idea_row))
    mo_row = conn.execute("SELECT status, result_json FROM market_opportunity_analyses WHERE idea_id=? AND result_json IS NOT NULL ORDER BY id DESC LIMIT 1", (idea_id,)).fetchone()
    comp_row = conn.execute("SELECT status, result_json FROM competitor_analyses WHERE idea_id=? AND result_json IS NOT NULL ORDER BY id DESC LIMIT 1", (idea_id,)).fetchone()
    conn.close()

    mo = json.loads(mo_row[1]) if mo_row else None
    comp = json.loads(comp_row[1]) if comp_row else None

    report = generate_validation_report(
        extracted_details=extracted,
        market_opportunity=mo,
        market_opportunity_status=mo_row[0] if mo_row else None,
        competitor_analysis=comp,
        competitor_analysis_status=comp_row[0] if comp_row else None,
    )
    pdf_bytes = render_validation_report_pdf(report)
    assert pdf_bytes.startswith(b"%PDF")
    assert len(pdf_bytes) > 5000
