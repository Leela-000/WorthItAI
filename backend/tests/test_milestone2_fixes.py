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

from database import Base  # noqa: E402
from main import app  # noqa: E402
from models import Idea, MarketOpportunityAnalysis  # noqa: E402
from routes import idea_routes  # noqa: E402
from agents import idea_extraction, market_analysis, competitor_agent  # noqa: E402
from agents.market_opportunity import (  # noqa: E402
    _normalize_llm_payload,
    _select_prompt_sources,
    analyze_market_opportunity,
    build_market_research_queries,
    normalize_extracted_idea,
)


def _fake_groq(payload):
    content = payload if isinstance(payload, str) else json.dumps(payload)

    class _Completions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
            )

    return SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))


def test_cors_allows_production_and_localhost_and_blocks_unknown():
    with TestClient(app) as client:
        prod = client.options(
            "/api/ideas/submit",
            headers={
                "Origin": "https://worth-it-ai.vercel.app",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert prod.status_code == 200
        assert prod.headers.get("access-control-allow-origin") == "https://worth-it-ai.vercel.app"

        preview = client.options(
            "/api/ideas/submit",
            headers={
                "Origin": "https://worth-it-ai-git-main-innovexa-06fc.vercel.app",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert preview.status_code == 200
        assert (
            preview.headers.get("access-control-allow-origin")
            == "https://worth-it-ai-git-main-innovexa-06fc.vercel.app"
        )

        local = client.options(
            "/api/ideas/submit",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert local.status_code == 200
        assert local.headers.get("access-control-allow-origin") == "http://localhost:5173"

        evil = client.options(
            "/api/ideas/submit",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert evil.headers.get("access-control-allow-origin") is None


def test_lazy_groq_clients_fail_clearly_without_key(monkeypatch):
    monkeypatch.setattr(idea_extraction, "client", None)
    monkeypatch.setattr(market_analysis, "client", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with pytest.raises(idea_extraction.IdeaExtractionConfigError, match="GROQ_API_KEY"):
        idea_extraction._get_groq_client()

    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        market_analysis._get_groq_client()


def test_extract_idea_parses_fenced_json_and_validates_fields(monkeypatch):
    fenced_response = """```json
    {
      "startup_name": "DormBudget",
      "industry": "FinTech",
      "problem": "Students struggle to split and track shared hostel expenses.",
      "solution": "Mobile budgeting and bill-splitting app for students.",
      "target_audience": "College students",
      "summary": "A student budgeting and expense-splitting app."
    }
    ```"""
    monkeypatch.setattr(idea_extraction, "client", _fake_groq(fenced_response))

    extracted = idea_extraction.extract_idea("A student budgeting app for shared hostel bills.")
    assert extracted["startup_name"] == "DormBudget"
    assert extracted["industry"] == "FinTech"
    assert extracted["solution"] == "Mobile budgeting and bill-splitting app for students."

    incomplete_client = _fake_groq(json.dumps({"startup_name": "OnlyName"}))
    monkeypatch.setattr(idea_extraction, "client", incomplete_client)
    with pytest.raises(idea_extraction.IdeaExtractionError, match="incomplete"):
        idea_extraction.extract_idea("A vague idea")


def test_submit_endpoint_returns_503_when_groq_key_missing(monkeypatch):
    monkeypatch.setattr(idea_extraction, "client", None)
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    with TestClient(app) as client:
        resp = client.post("/api/ideas/submit", json={"idea_text": "An app for college students to budget."})
        assert resp.status_code == 503
        assert "GROQ_API_KEY" in resp.json()["detail"]


def test_queries_focus_on_product_category_not_only_broad_industry():
    idea = normalize_extracted_idea({
        "startup_name": "DormBudget",
        "industry": "Financial Services",
        "problem": "College students overspend on food and shared hostel expenses.",
        "solution": "A mobile app for student budgeting and shared expense tracking in India.",
        "target_audience": "University students in India",
    })
    queries = build_market_research_queries(idea)
    assert len(queries) == 4
    assert "student budgeting" in queries[0].lower()
    assert "india" in queries[0].lower()
    assert "population" in queries[1].lower()


def test_select_prompt_sources_preserves_quantitative_reports_beyond_top_8():
    sources = [
        {
            "title": f"General Gov Note {i}",
            "url": f"https://www.ed.gov/note-{i}",
            "content": "Qualitative policy overview with no market numbers.",
            "credibility_tier": "government_official",
        }
        for i in range(10)
    ]
    sources.append({
        "title": "Student Budgeting App Market Report 2025",
        "url": "https://www.fortunebusinessinsights.com/student-budgeting-market",
        "content": "Global personal finance app market size reached $1.4 billion in 2025 at 14.2% CAGR with 42% adoption.",
        "credibility_tier": "web_source",
    })
    selected = _select_prompt_sources(sources, max_sources=10)
    urls = [s["url"] for s in selected]
    assert "https://www.fortunebusinessinsights.com/student-budgeting-market" in urls


def test_normalize_llm_payload_coerces_types_and_tam_sam_som_grounding():
    sources = [
        {
            "title": "Personal Finance App Market 2025",
            "url": "https://www.statista.com/outlook/personal-finance-apps",
            "content": "Global personal finance app market size is $1.8 billion in 2025.",
        },
        {
            "title": "College Student Population Report",
            "url": "https://nces.ed.gov/programs/coe/student-population",
            "content": "There are 19 million US college students, average app spend $24/year.",
        },
    ]
    raw_llm = {
        "status": "completed",
        "market_overview": {"industry": "FinTech", "market_category": "Student Budgeting Apps"},
        "market_demand": {"demand_summary": "Growing student demand."},
        "market_size": {
            "tam": {
                "value": "$1.8B",
                "unit": "USD billions",
                "currency": "USD",
                "year": 2025,
                "geographic_scope": "Global",
                "estimation_type": "reported",
                "source_title": "Personal Finance App Market 2025",
                "source_url": "https://statista.com/outlook/personal-finance-apps/",
                "evidence_status": "verified",
            },
            "sam": {
                "value": "456",
                "display_value": "$456M",
                "unit": "USD millions",
                "currency": "USD",
                "year": 2025,
                "geographic_scope": "United States",
                "estimation_type": "calculated",
                "formula": "19M US college students * $24/year",
                "assumptions": "19M students at $24 annual subscription",
                "input_sources": [
                    {"title": "NCES Student Population", "url": "https://nces.ed.gov/programs/coe/student-population"}
                ],
                "evidence_status": "partial",
            },
            "som": None,
            "currency": "USD",
            "methodology": "Top-down global TAM + bottom-up US SAM",
            "evidence_status": "partial",
            "explanation": "TAM directly reported; SAM calculated from NCES student count.",
        },
        "market_trends": [
            {
                "title": "Mobile Budgeting Growth",
                "category": "consumer_behaviour",
                "description": "Rising student app usage.",
                "impact": "Positive",
                "supporting_sources": ["https://www.statista.com/outlook/personal-finance-apps"],
            }
        ],
        "customer_segments": [
            {
                "segment_name": "US College Undergraduates",
                "business_model_type": "B2C",
                "segment_description": "Students managing monthly budgets.",
                "estimated_attractiveness": "high",
                "evidence_status": "supported",
                "willingness_to_pay": {"assessment": "$24/year benchmark", "evidence_status": "partial"},
                "evidence_sources": [{"title": "NCES", "url": "https://nces.ed.gov/programs/coe/student-population"}],
            }
        ],
    }

    normalized = _normalize_llm_payload(raw_llm)
    assert normalized["market_size"]["tam"]["value"] == 1.8
    assert normalized["market_size"]["tam"]["year"] == "2025"

    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "DormBudget",
            "industry": "FinTech",
            "problem": "Students struggle to budget monthly expenses.",
            "solution": "Student budgeting mobile app.",
            "target_audience": "US college students",
        },
        search_fn=lambda q, **kw: sources,
        llm_client=_fake_groq(raw_llm),
    )
    assert result.market_size.tam is not None
    assert result.market_size.tam.estimation_type == "directly_reported"
    assert result.market_size.sam is not None
    assert result.market_size.sam.estimation_type == "calculated"
    assert result.market_size.sam.source_url == "https://nces.ed.gov/programs/coe/student-population"
    assert result.customer_segments[0].estimated_attractiveness == "High"


def test_duplicate_or_inflated_sam_is_omitted():
    sources = [
        {
            "title": "Global Market Report",
            "url": "https://www.statista.com/report",
            "content": "Global market size is $10B in 2025.",
        }
    ]
    payload = {
        "status": "completed",
        "market_overview": {"industry": "SaaS", "market_category": "Analytics"},
        "market_demand": {},
        "market_size": {
            "tam": {
                "value": 10.0,
                "display_value": "$10B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "source_url": "https://www.statista.com/report",
                "evidence_status": "supported",
            },
            "sam": {
                "value": 10.0,
                "display_value": "$10B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "source_url": "https://www.statista.com/report",
                "evidence_status": "supported",
            },
            "som": None,
            "evidence_status": "partial",
            "explanation": "Global TAM only.",
        },
        "customer_segments": [],
    }
    result = analyze_market_opportunity(
        extracted_details={
            "industry": "SaaS",
            "problem": "Teams lack clean dashboards.",
            "solution": "Self-serve analytics tool.",
            "target_audience": "SMBs",
        },
        search_fn=lambda q, **kw: sources,
        llm_client=_fake_groq(payload),
    )
    assert result.market_size.tam is not None
    assert result.market_size.sam is None
    assert any("duplicated" in lim.lower() for lim in result.limitations)


def test_modeled_sam_som_allowed_without_fake_url_and_preserves_real_tam():
    sources = [
        {
            "title": "Personal Finance Apps Market Report",
            "url": "https://www.statista.com/outlook/personal-finance-apps",
            "content": "Personal finance app market size reached $1.30B globally in 2025.",
        }
    ]
    payload = {
        "status": "completed",
        "market_overview": {"industry": "FinTech", "market_category": "Student Budgeting"},
        "market_demand": {},
        "market_size": {
            "tam": {
                "value": 1.3,
                "display_value": "$1.30B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "estimation_type": "directly_reported",
                "source_title": "Personal Finance Apps Market Report",
                "source_url": "https://www.statista.com/outlook/personal-finance-apps",
                "evidence_status": "supported",
            },
            "sam": {
                "value": 120.0,
                "display_value": "$120M",
                "unit": "USD millions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "India",
                "estimation_type": "estimated",
                "formula": "10M urban college students * $12/year",
                "assumptions": "Estimated 10M smartphone-active students at $12/year ARPU.",
                "context_note": "Modeled bottom-up serviceable market for India.",
                "source_url": None,
                "evidence_status": "estimated",
            },
            "som": {
                "value": 2.4,
                "display_value": "$2.4M",
                "unit": "USD millions",
                "currency": "USD",
                "year": "2025-2027",
                "geographic_scope": "India",
                "estimation_type": "estimated",
                "formula": "200,000 active paying users * $12/year",
                "assumptions": "Year 1-3 realistic campus adoption target.",
                "context_note": "Early obtainable market across tier-1 hostel campuses.",
                "source_url": None,
                "evidence_status": "estimated",
            },
            "currency": "USD",
            "evidence_status": "partial",
            "explanation": "TAM is source-backed; SAM and SOM are transparently modeled.",
        },
        "customer_segments": [],
    }
    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "DormBudget",
            "industry": "FinTech",
            "problem": "Students struggle to budget monthly expenses.",
            "solution": "Student budgeting mobile app.",
            "target_audience": "College students in India",
        },
        search_fn=lambda q, **kw: sources,
        llm_client=_fake_groq(payload),
    )
    assert result.market_size.tam.display_value == "$1.30B"
    assert result.market_size.sam.display_value == "$120M"
    assert result.market_size.sam.evidence_status == "estimated"
    assert result.market_size.som.display_value == "$2.4M"
    assert result.market_size.som.evidence_status == "estimated"
    assert result.market_size.evidence_status == "partial"


def test_two_pass_populates_trends_opportunities_barriers_recommendations_and_preserves_on_pass2_failure():
    sources = [
        {
            "title": "EdTech Growth Report 2025",
            "url": "https://www.statista.com/edtech-growth",
            "content": "AI study planners are growing at 18% CAGR while student data privacy remains a key barrier.",
        }
    ]
    pass1_payload = {
        "status": "completed",
        "market_overview": {"industry": "EdTech", "market_category": "Adaptive Study Planners"},
        "market_demand": {"demand_summary": "Students struggle to organize study materials."},
        "market_size": {
            "tam": {
                "value": 5.0,
                "display_value": "$5B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "source_url": "https://www.statista.com/edtech-growth",
                "evidence_status": "supported",
            },
            "sam": None,
            "som": None,
            "evidence_status": "partial",
            "explanation": "TAM grounded.",
        },
        "customer_segments": [
            {
                "segment_name": "College STEM Students",
                "business_model_type": "B2C",
                "segment_description": "Undergraduate STEM learners.",
            }
        ],
    }
    pass2_payload = {
        "recommended_target_segment": {
            "segment_name": "College STEM Students",
            "rationale": "Highest urgency around exam schedules.",
            "key_advantages": ["Campus network effects"],
            "initial_go_to_market_focus": "Engineering clubs",
            "evidence_sources": [{"title": "EdTech", "url": "https://www.statista.com/edtech-growth"}],
        },
        "market_trends": [
            {
                "title": "AI Adaptive Pacing Growth",
                "category": "growth_indicator",
                "description": "AI study planners growing at 18% CAGR.",
                "why_it_matters": "Validates demand for personalized study schedules.",
                "supporting_evidence": "18% CAGR reported.",
                "year": "2025",
                "impact": "positive",
                "supporting_sources": ["https://www.statista.com/edtech-growth"],
            }
        ],
        "market_opportunities": [
            {
                "title": "Exam-focused scheduling gap",
                "description": "Generic calendars lack syllabus pacing.",
                "relevance_to_startup": "Core value proposition.",
                "evidence": "Reported in EdTech survey.",
                "validation_status": "Source-backed",
                "level": "High",
                "regulatory_concern": False,
                "supporting_sources": ["https://www.statista.com/edtech-growth"],
            }
        ],
        "market_barriers": [
            {
                "title": "Student Data Privacy Compliance",
                "description": "FERPA/GDPR compliance needed for student records.",
                "relevance_to_startup": "Required before university partnerships.",
                "evidence": "Highlighted as key barrier.",
                "validation_status": "Source-backed",
                "category": "Regulation",
                "level": "Medium",
                "regulatory_concern": True,
                "supporting_sources": ["https://www.statista.com/edtech-growth"],
            }
        ],
        "market_entry_assessment": {
            "regulatory_concerns": ["FERPA compliance"],
            "market_uncertainties": ["Student paid conversion"],
            "recommended_entry_approach": "Launch direct-to-student freemium first.",
        },
        "recommendations": [
            {
                "title": "Validate exam-prep willingness to pay",
                "category": "Pricing Validation",
                "action": "Test $5/mo exam-season tier with 30 STEM students.",
                "rationale": "Pricing benchmarks are missing in sources.",
                "expected_benefit": "Confirms unit economics early.",
                "supporting_sources": ["https://www.statista.com/edtech-growth"],
                "priority": "High",
            }
        ],
    }

    calls = {"n": 0}

    class _TwoPassCompletions:
        def create(self, **kwargs):
            calls["n"] += 1
            body = pass1_payload if calls["n"] == 1 else pass2_payload
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(body)))])

    two_pass_client = SimpleNamespace(chat=SimpleNamespace(completions=_TwoPassCompletions()))
    res = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow",
            "industry": "EdTech",
            "problem": "Students struggle to plan study schedules.",
            "solution": "AI adaptive study planner.",
            "target_audience": "College STEM students",
        },
        search_fn=lambda q, **kw: sources,
        llm_client=two_pass_client,
    )
    assert calls["n"] == 2
    assert len(res.market_trends) == 1
    assert res.market_trends[0].why_it_matters == "Validates demand for personalized study schedules."
    assert len(res.market_opportunities) == 1
    assert len(res.market_barriers) == 1
    assert len(res.recommendations) == 1
    assert res.recommended_target_segment.segment_name == "College STEM Students"
    assert res.market_entry_assessment.recommended_entry_approach == "Launch direct-to-student freemium first."

    # Also verify graceful partial degradation when Pass 2 raises
    fail_calls = {"n": 0}

    class _FailPass2Completions:
        def create(self, **kwargs):
            fail_calls["n"] += 1
            if fail_calls["n"] == 1:
                return SimpleNamespace(
                    choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(pass1_payload)))]
                )
            raise RuntimeError("Transient Pass 2 failure")

    res_partial = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow",
            "industry": "EdTech",
            "problem": "Students struggle to plan study schedules.",
            "solution": "AI adaptive study planner.",
            "target_audience": "College STEM students",
        },
        search_fn=lambda q, **kw: sources,
        llm_client=SimpleNamespace(chat=SimpleNamespace(completions=_FailPass2Completions())),
    )
    assert res_partial.status == "partial"
    assert res_partial.market_size.tam.display_value == "$5B"
    assert len(res_partial.customer_segments) == 1


def test_competitor_agent_error_sets_error_status_and_rerun_reuses_last_valid_market(tmp_path, monkeypatch):
    db_file = tmp_path / "test_m2_fixes.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[idea_routes.get_db] = override_db
    try:
        with TestClient(app) as client:
            # 1. Empty idea text rejected with 400
            bad = client.post("/api/ideas/submit", json={"idea_text": "   "})
            assert bad.status_code == 400

            # 2. Competitor agent returning error sets status="error"
            monkeypatch.setattr(idea_routes, "extract_idea", lambda t: {
                "startup_name": "DormBudget",
                "industry": "FinTech",
                "problem": "Student overspending",
                "solution": "Student budgeting app",
                "target_audience": "College students",
                "summary": "Student budgeting app",
            })
            monkeypatch.setattr(idea_routes, "search_web", lambda q: [])
            monkeypatch.setattr(idea_routes, "analyze_market", lambda d, w: {
                "market_insights": [], "existing_solutions": [], "research_signals": []
            })
            monkeypatch.setattr(
                idea_routes,
                "analyze_market_opportunity",
                lambda **kw: SimpleNamespace(
                    status="completed",
                    model_dump=lambda mode=None: {
                        "status": "completed",
                        "customer_segments": [{"segment_name": "College Students"}],
                        "recommended_target_segment": {"segment_name": "College Students"},
                        "sources": [{"title": "S1", "url": "https://example.com/s1", "content": "info"}],
                    },
                ),
            )
            monkeypatch.setattr(competitor_agent, "client", None)
            monkeypatch.delenv("GROQ_API_KEY", raising=False)

            resp = client.post("/api/ideas/submit", json={"idea_text": "A student budgeting app."})
            assert resp.status_code == 200
            body = resp.json()
            assert body["competitor_analysis_status"] == "error"
            assert body["competitor_analysis"]["status"] == "error"
            assert body["competitor_analysis_error"]

            idea_id = body["idea_id"]

            # 3. Simulate a subsequent failed MarketOpportunityAnalysis record;
            #    competitor rerun must still receive valid segments from earlier record!
            db = TestingSession()
            db.add(MarketOpportunityAnalysis(
                idea_id=idea_id,
                status="error",
                result_json=None,
                error_message="Transient timeout",
            ))
            db.commit()
            db.close()

            captured = {}

            def _fake_analyze_competitors(**kwargs):
                captured.update(kwargs)
                return {"status": "completed", "competitors": [{"company": "Mint"}], "sources": []}

            monkeypatch.setattr(idea_routes, "analyze_competitors", _fake_analyze_competitors)

            rerun = client.post(f"/api/ideas/{idea_id}/competitor-analysis")
            assert rerun.status_code == 200
            assert captured["customer_segments"] == [{"segment_name": "College Students"}]
            assert captured["recommended_target_segment"] == {"segment_name": "College Students"}
            assert len(captured["existing_sources"]) == 1
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
