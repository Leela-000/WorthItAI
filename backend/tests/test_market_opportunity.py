import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend directory is importable regardless of pytest invocation cwd
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base  # noqa: E402
from main import app  # noqa: E402
from routes import idea_routes  # noqa: E402
from agents.web_search import TavilySearchError, deduplicate_sources  # noqa: E402
from agents.market_opportunity import (  # noqa: E402
    InvalidIdeaInputError,
    MarketAnalysisGenerationError,
    MarketResearchUnavailableError,
    analyze_market_opportunity,
)
from schemas import CompetitorAnalysisResult  # noqa: E402


def _make_fake_groq_client(payload):
    """Create a minimal Groq-compatible mock client returning `payload`."""
    content = payload if isinstance(payload, str) else json.dumps(payload)

    class _FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
            )

    class _FakeChat:
        completions = _FakeCompletions()

    class _FakeGroq:
        chat = _FakeChat()

    return _FakeGroq()


def _sample_sources():
    return [
        {
            "title": "Global EdTech Market Report 2025",
            "url": "https://www.statista.com/outlook/edtech-report-2025",
            "content": "Global online learning market size reached USD 185 billion in 2025 with strong demand for adaptive tools.",
            "published_date": "2025-03-01",
        },
        {
            "title": "U.S. Department of Education Digital Learning Survey",
            "url": "https://www.ed.gov/digital-learning-survey",
            "content": "College students report high drop-off rates in self-paced courses due to lack of personalized guidance.",
            "published_date": "2025-01-15",
        },
        {
            "title": "B2B SaaS Compliance Automation Adoption",
            "url": "https://www.gartner.com/en/research/compliance-saas",
            "content": "Mid-market finance teams spend 18 hours weekly on manual audit prep and show willingness to pay $500-$1500/month.",
            "published_date": "2025-02-10",
        },
    ]


def _valid_b2c_payload():
    return {
        "status": "completed",
        "market_overview": {
            "industry": "Education & Learning",
            "market_category": "AI Adaptive Learning Platforms",
            "geographic_scope": "Global (focus on North America & India)",
            "current_market_conditions": "Growing adoption of personalized digital study tools among university learners.",
            "relevant_trends_summary": "AI tutoring and adaptive curriculum planning are expanding rapidly.",
            "supporting_sources": ["https://www.statista.com/outlook/edtech-report-2025"],
        },
        "market_demand": {
            "evidence_of_demand": [
                {
                    "claim": "Students report high drop-off in non-personalized online courses.",
                    "source_title": "U.S. Department of Education Digital Learning Survey",
                    "source_url": "https://www.ed.gov/digital-learning-survey",
                }
            ],
            "existing_customer_problems": ["One-size-fits-all course pacing", "Lack of structured study roadmaps"],
            "demand_drivers": ["Growth in self-directed STEM learning", "Rise of online certification prep"],
            "adoption_barriers": ["Student price sensitivity", "Trust in AI accuracy"],
            "emerging_opportunities": ["LMS integration", "Exam-specific adaptive study plans"],
            "demand_summary": "Strong evidence of demand for personalized study guidance.",
        },
        "market_size": {
            "tam": {
                "value": 185.0,
                "display_value": "$185B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "source_title": "Global EdTech Market Report 2025",
                "source_url": "https://www.statista.com/outlook/edtech-report-2025",
                "source_date": "2025-03-01",
                "assumptions": "Total global online learning market reported by Statista.",
                "evidence_status": "supported",
            },
            "sam": None,
            "som": None,
            "currency": "USD",
            "methodology": "Top-down global online learning TAM from Statista; SAM/SOM omitted due to insufficient sub-segment data.",
            "evidence_status": "partial",
            "explanation": "TAM is supported by Statista 2025; SAM and SOM lack verified segment-level figures.",
        },
        "market_trends": [
            {
                "title": "Adaptive AI Study Planning",
                "category": "technology_change",
                "description": "Students increasingly adopt AI tools to structure study schedules.",
                "impact": "positive",
                "supporting_sources": ["https://www.ed.gov/digital-learning-survey"],
            }
        ],
        "customer_segments": [
            {
                "segment_name": "Undergraduate STEM Students",
                "business_model_type": "B2C",
                "segment_description": "College students aged 18-24 juggling coursework and technical interview prep.",
                "customer_profile": {
                    "demographics": "Ages 18-24, university undergraduates",
                    "geography": "Urban & university towns globally",
                    "psychographics": "Goal-oriented, self-improvement driven",
                    "behaviours": "Heavy mobile & laptop learners supplementing lectures online",
                    "industry_and_org_size": None,
                },
                "needs": ["Structured weekly study plans", "Progress tracking"],
                "pain_points": ["Overwhelmed by scattered tutorials", "Low completion rates"],
                "existing_alternatives": ["YouTube playlists", "Coursera", "Notion templates"],
                "buying_motivations": ["Better grades", "Internship readiness"],
                "willingness_to_pay": {
                    "assessment": "Insufficient direct pricing evidence in retrieved sources.",
                    "evidence_status": "insufficient_data",
                    "source_url": None,
                },
                "estimated_attractiveness": "High",
                "attractiveness_explanation": "Large, digitally native population with acute scheduling pain.",
                "evidence_sources": [
                    {
                        "title": "U.S. Department of Education Digital Learning Survey",
                        "url": "https://www.ed.gov/digital-learning-survey",
                    }
                ],
            },
            {
                "segment_name": "Working Certification Seekers",
                "business_model_type": "B2C",
                "segment_description": "Early-career professionals aged 24-34 studying part-time.",
                "customer_profile": {
                    "demographics": "Ages 24-34, full-time employees",
                    "geography": "Major metro hubs",
                    "psychographics": "Career-focused, time-constrained",
                    "behaviours": "Evening and weekend learners",
                    "industry_and_org_size": None,
                },
                "needs": ["Time-boxed study schedules"],
                "pain_points": ["Limited hours after work"],
                "existing_alternatives": ["Udemy", "Bootcamps"],
                "buying_motivations": ["Promotion or career switch"],
                "willingness_to_pay": {
                    "assessment": "Insufficient evidence in retrieved sources.",
                    "evidence_status": "insufficient_data",
                    "source_url": None,
                },
                "estimated_attractiveness": "Medium",
                "attractiveness_explanation": "Strong motivation, smaller volume than university cohort.",
                "evidence_sources": [
                    {
                        "title": "Global EdTech Market Report 2025",
                        "url": "https://www.statista.com/outlook/edtech-report-2025",
                    }
                ],
            },
        ],
        "recommended_target_segment": {
            "segment_name": "Undergraduate STEM Students",
            "rationale": "Highest urgency and organic campus word-of-mouth potential.",
            "key_advantages": ["Clear academic calendar triggers", "High digital adoption"],
            "initial_go_to_market_focus": "Partner with university STEM clubs for initial beta.",
            "evidence_sources": [
                {
                    "title": "U.S. Department of Education Digital Learning Survey",
                    "url": "https://www.ed.gov/digital-learning-survey",
                }
            ],
        },
        "market_opportunities": [
            {
                "title": "Personalized Retention Gap",
                "description": "High drop-off in generic MOOCs leaves room for adaptive planners.",
                "category": "Product Differentiation",
                "level": "High",
                "regulatory_concern": False,
                "supporting_sources": ["https://www.ed.gov/digital-learning-survey"],
            }
        ],
        "market_barriers": [
            {
                "title": "Student Data Privacy Compliance",
                "description": "EdTech tools serving students must comply with FERPA/GDPR data rules.",
                "category": "Regulation",
                "level": "Medium",
                "regulatory_concern": True,
                "supporting_sources": ["https://www.ed.gov/digital-learning-survey"],
            }
        ],
        "market_entry_assessment": {
            "regulatory_concerns": ["FERPA / student data protection rules"],
            "market_uncertainties": ["Exact student subscription conversion rate"],
            "recommended_entry_approach": "Start with a free tier for STEM undergraduates and validate paid exam-prep add-ons.",
        },
        "recommendations": [
            {
                "title": "Validate Pricing with Pilot Cohort",
                "action": "Run willingness-to-pay interviews with 30 undergraduate STEM learners.",
                "rationale": "Retrieved sources did not verify student pricing thresholds.",
                "priority": "High",
            }
        ],
        "limitations": ["Student willingness-to-pay pricing benchmarks were not available in retrieved sources."],
    }


def _valid_b2b_payload():
    payload = _valid_b2c_payload()
    payload["market_overview"]["industry"] = "FinTech & Compliance"
    payload["market_overview"]["market_category"] = "B2B Audit Automation SaaS"
    payload["customer_segments"] = [
        {
            "segment_name": "Mid-Market Finance & Accounting Teams",
            "business_model_type": "B2B",
            "segment_description": "Companies with 50-500 employees preparing for annual SOC2 and financial audits.",
            "customer_profile": {
                "demographics": "VP Finance, Controllers, Compliance Leads",
                "geography": "North America & UK",
                "psychographics": "Risk-averse, efficiency-driven",
                "behaviours": "Multi-stakeholder procurement with security reviews",
                "industry_and_org_size": "SaaS & FinTech companies, 50-500 employees",
            },
            "needs": ["Automated evidence collection", "Audit trail tracking"],
            "pain_points": ["18+ hours/week spent on manual spreadsheet audit prep"],
            "existing_alternatives": ["Manual spreadsheets", "Legacy GRC suites"],
            "buying_motivations": ["Faster audit sign-off", "Lower external auditor fees"],
            "willingness_to_pay": {
                "assessment": "Evidence indicates willingness to pay $500-$1,500/month for mid-market compliance SaaS.",
                "evidence_status": "supported",
                "source_url": "https://www.gartner.com/en/research/compliance-saas",
            },
            "estimated_attractiveness": "High",
            "attractiveness_explanation": "Clear ROI and verified monthly SaaS budget allocation.",
            "evidence_sources": [
                {
                    "title": "B2B SaaS Compliance Automation Adoption",
                    "url": "https://www.gartner.com/en/research/compliance-saas",
                }
            ],
        }
    ]
    payload["recommended_target_segment"] = {
        "segment_name": "Mid-Market Finance & Accounting Teams",
        "rationale": "Verified pain point (18 hours/week) and proven budget ($500-$1,500/month).",
        "key_advantages": ["Shorter sales cycle than Fortune 500", "Quantifiable time savings"],
        "initial_go_to_market_focus": "Target Series A-C SaaS controllers preparing for SOC2.",
        "evidence_sources": [
            {
                "title": "B2B SaaS Compliance Automation Adoption",
                "url": "https://www.gartner.com/en/research/compliance-saas",
            }
        ],
    }
    return payload


# ---------------------------------------------------------------------------
# 1. Valid extracted startup idea
# ---------------------------------------------------------------------------
def test_valid_extracted_startup_idea():
    sources = _sample_sources()
    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow AI",
            "industry": "Education & Learning",
            "problem": "College students lack personalized study plans for self-paced STEM learning.",
            "solution": "AI adaptive study planner that builds custom roadmaps.",
            "target_audience": "Undergraduate STEM college students",
            "summary": "Personalized AI study planning app for college learners.",
        },
        search_fn=lambda q, **kw: sources[:2],
        llm_client=_make_fake_groq_client(_valid_b2c_payload()),
    )
    assert result.status == "completed"
    assert result.market_overview.industry == "Education & Learning"
    assert len(result.research_queries_used) >= 3
    assert len(result.sources) >= 2
    assert result.market_size.tam is not None
    assert result.market_size.tam.display_value == "$185B"


# ---------------------------------------------------------------------------
# 2. Empty or incomplete startup idea
# ---------------------------------------------------------------------------
def test_empty_or_incomplete_startup_idea():
    with pytest.raises(InvalidIdeaInputError):
        analyze_market_opportunity(
            extracted_details={"startup_name": "", "industry": "", "problem": ""},
            search_fn=lambda q, **kw: [],
            llm_client=_make_fake_groq_client(_valid_b2c_payload()),
        )


# ---------------------------------------------------------------------------
# 3. Tavily returning multiple research results (dedup + metadata preservation)
# ---------------------------------------------------------------------------
def test_tavily_multiple_results_preserved_and_deduplicated():
    raw_items = [
        {
            "title": "Blog Post",
            "url": "https://exampleblog.com/edtech/",
            "content": "General blog about edtech.",
        },
        {
            "title": "Official Survey",
            "url": "https://www.ed.gov/digital-learning-survey",
            "content": "Official education survey findings.",
            "published_date": "2025-01-15",
        },
        {
            "title": "Duplicate Official Survey",
            "url": "https://www.ed.gov/digital-learning-survey/",
            "content": "Duplicate URL with trailing slash.",
        },
    ]
    deduped = deduplicate_sources(raw_items)
    assert len(deduped) == 2
    # Higher-credibility government source sorted first
    assert deduped[0]["credibility_tier"] == "government_official"
    assert deduped[0]["published_date"] == "2025-01-15"
    assert deduped[0]["source"] == "ed.gov"


# ---------------------------------------------------------------------------
# 4. Tavily returning no results -> explicit insufficient_data, no fabrication
# ---------------------------------------------------------------------------
def test_tavily_no_results_returns_insufficient_data_without_calling_groq():
    class _FailIfCalledGroq:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    raise AssertionError("Groq should not fabricate analysis when Tavily returns no results.")

    result = analyze_market_opportunity(
        extracted_details={
            "industry": "Quantum Agriculture",
            "problem": "Farmers lack quantum crop telemetry.",
            "solution": "Quantum sensor platform.",
            "target_audience": "Commercial farms",
        },
        search_fn=lambda q, **kw: [],
        llm_client=_FailIfCalledGroq(),
    )
    assert result.status == "insufficient_data"
    assert result.market_size.evidence_status == "insufficient_data"
    assert result.market_size.tam is None
    assert result.market_size.sam is None
    assert result.market_size.som is None
    assert result.customer_segments == []
    assert any("no supporting external" in lim.lower() for lim in result.limitations)


def test_tavily_total_failure_raises_error_instead_of_fake_success():
    def _failing_search(q, **kw):
        raise TavilySearchError("Tavily API connection timeout")

    with pytest.raises(MarketResearchUnavailableError):
        analyze_market_opportunity(
            extracted_details={
                "industry": "HealthTech",
                "problem": "Clinics struggle with appointment no-shows.",
                "solution": "Automated SMS scheduling assistant.",
                "target_audience": "Independent medical clinics",
            },
            search_fn=_failing_search,
            llm_client=_make_fake_groq_client(_valid_b2c_payload()),
        )


# ---------------------------------------------------------------------------
# 5. Groq returning valid structured output
# ---------------------------------------------------------------------------
def test_groq_valid_structured_output_and_partial_tavily():
    call_count = {"n": 0}

    def _partial_search(q, **kw):
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise TavilySearchError("Transient timeout")
        return _sample_sources()

    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow AI",
            "industry": "Education & Learning",
            "problem": "Students struggle with unstructured self-study.",
            "solution": "AI personalized learning roadmap.",
            "target_audience": "College STEM students",
        },
        search_fn=_partial_search,
        llm_client=_make_fake_groq_client(_valid_b2c_payload()),
    )
    assert result.status == "partial"
    assert any("failed" in lim.lower() for lim in result.limitations)
    assert result.recommended_target_segment.segment_name == "Undergraduate STEM Students"


# ---------------------------------------------------------------------------
# 6. Groq returning malformed output -> raises MarketAnalysisGenerationError
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "bad_output",
    [
        "not json at all {{{",
        json.dumps({}),
        json.dumps({"market_overview": "wrong-type"}),
    ],
)
def test_groq_malformed_output_raises_error(bad_output):
    with pytest.raises(MarketAnalysisGenerationError):
        analyze_market_opportunity(
            extracted_details={
                "industry": "Education & Learning",
                "problem": "Students struggle to organize study materials.",
                "solution": "AI study assistant.",
                "target_audience": "College students",
            },
            search_fn=lambda q, **kw: _sample_sources(),
            llm_client=_make_fake_groq_client(bad_output),
        )


# ---------------------------------------------------------------------------
# 7. Market-size evidence insufficient (or hallucinated URL stripped)
# ---------------------------------------------------------------------------
def test_market_size_insufficient_or_unverified_url_is_nulled():
    payload = _valid_b2c_payload()
    # Inject a hallucinated URL not present in Tavily sources
    payload["market_size"]["tam"]["source_url"] = "https://fabricated-report.example.com/fake-tam"
    payload["market_size"]["sam"] = None
    payload["market_size"]["som"] = None

    result = analyze_market_opportunity(
        extracted_details={
            "industry": "Education & Learning",
            "problem": "Students struggle with unstructured study.",
            "solution": "AI study planner.",
            "target_audience": "College students",
        },
        search_fn=lambda q, **kw: [_sample_sources()[1]],  # Does NOT include statista or fabricated URL
        llm_client=_make_fake_groq_client(payload),
    )
    assert result.market_size.tam is None
    assert result.market_size.sam is None
    assert result.market_size.som is None
    assert result.market_size.evidence_status == "insufficient_data"
    assert any("omitted" in lim.lower() for lim in result.limitations)


# ---------------------------------------------------------------------------
# 8. Customer segmentation for B2B ideas
# ---------------------------------------------------------------------------
def test_customer_segmentation_b2b():
    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "AuditPulse",
            "industry": "FinTech & Compliance",
            "problem": "Mid-market finance teams waste 18 hours weekly preparing audit evidence.",
            "solution": "Automated SOC2 and financial audit evidence collector.",
            "target_audience": "Mid-market SaaS finance and compliance teams",
        },
        search_fn=lambda q, **kw: [_sample_sources()[2]],
        llm_client=_make_fake_groq_client(_valid_b2b_payload()),
    )
    assert len(result.customer_segments) >= 1
    seg = result.customer_segments[0]
    assert seg.business_model_type == "B2B"
    assert seg.customer_profile.industry_and_org_size is not None
    assert seg.willingness_to_pay.evidence_status == "supported"
    assert result.recommended_target_segment.segment_name == "Mid-Market Finance & Accounting Teams"


# ---------------------------------------------------------------------------
# 9. Customer segmentation for B2C ideas
# ---------------------------------------------------------------------------
def test_customer_segmentation_b2c():
    result = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow AI",
            "industry": "Education & Learning",
            "problem": "College students abandon self-paced courses without personalized pacing.",
            "solution": "AI adaptive study schedule mobile app.",
            "target_audience": "Undergraduate students aged 18-24",
        },
        search_fn=lambda q, **kw: _sample_sources()[:2],
        llm_client=_make_fake_groq_client(_valid_b2c_payload()),
    )
    assert len(result.customer_segments) == 2
    assert all(seg.business_model_type == "B2C" for seg in result.customer_segments)
    assert result.customer_segments[0].customer_profile.demographics is not None


# ---------------------------------------------------------------------------
# 10. FastAPI API integration tests (/submit and /market-opportunity)
# ---------------------------------------------------------------------------
@pytest.fixture()
def isolated_client(tmp_path):
    db_file = tmp_path / "test_worthit.db"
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


def test_api_submit_and_get_idea_integration(isolated_client, monkeypatch):
    monkeypatch.setattr(
        idea_routes,
        "extract_idea",
        lambda idea_text: {
            "startup_name": "StudyFlow AI",
            "industry": "Education & Learning",
            "problem": "Students struggle with unstructured study.",
            "solution": "AI adaptive study planner.",
            "target_audience": "College STEM students",
            "summary": "AI adaptive study roadmap platform.",
        },
    )
    monkeypatch.setattr(
        idea_routes,
        "search_web",
        lambda query: _sample_sources()[:2],
    )
    monkeypatch.setattr(
        idea_routes,
        "analyze_market",
        lambda details, web_results: {
            "market_insights": [],
            "existing_solutions": [],
            "research_signals": [],
        },
    )

    sample_mo = analyze_market_opportunity(
        extracted_details={
            "startup_name": "StudyFlow AI",
            "industry": "Education & Learning",
            "problem": "Students struggle with unstructured study.",
            "solution": "AI adaptive study planner.",
            "target_audience": "College STEM students",
        },
        search_fn=lambda q, **kw: _sample_sources()[:2],
        llm_client=_make_fake_groq_client(_valid_b2c_payload()),
    )
    monkeypatch.setattr(
        idea_routes,
        "analyze_market_opportunity",
        lambda **kwargs: sample_mo,
    )
    monkeypatch.setattr(
        idea_routes,
        "analyze_competitors",
        lambda **kwargs: CompetitorAnalysisResult(status="completed", limitations=["stub"]),
    )

    resp = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "An AI personalized study planner for STEM college students."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["idea_id"] >= 1
    assert body["extracted_details"]["startup_name"] == "StudyFlow AI"
    assert body["market_opportunity_status"] == "completed"
    assert body["market_opportunity"]["market_overview"]["industry"] == "Education & Learning"
    assert len(body["market_opportunity"]["customer_segments"]) == 2
    assert body["market_analysis"]["market_insights"] == []
    assert body["market_analysis"]["existing_solutions"] == []
    assert body["market_analysis"]["research_signals"] == []
    assert body["competitor_analysis_status"] == "completed"
    assert body["competitor_analysis"]["limitations"] == ["stub"]
    assert body["competitor_analysis_error"] is None

    # Verify persistence via GET /api/ideas/{idea_id}
    get_resp = isolated_client.get(f"/api/ideas/{body['idea_id']}")
    assert get_resp.status_code == 200
    get_body = get_resp.json()
    assert get_body["market_opportunity_status"] == "completed"
    assert get_body["market_opportunity"]["recommended_target_segment"]["segment_name"] == "Undergraduate STEM Students"
    assert "competitor_analysis" not in get_body


def test_api_submit_surfaces_market_opportunity_failure(isolated_client, monkeypatch):
    monkeypatch.setattr(
        idea_routes,
        "extract_idea",
        lambda idea_text: {
            "startup_name": "FailSafe",
            "industry": "FinTech",
            "problem": "Manual invoicing delays.",
            "solution": "Automated invoice reminders.",
            "target_audience": "Freelancers",
            "summary": "Invoice tool for freelancers.",
        },
    )
    monkeypatch.setattr(idea_routes, "search_web", lambda query: [])
    monkeypatch.setattr(
        idea_routes,
        "analyze_market",
        lambda details, web_results: {"market_insights": [], "existing_solutions": [], "research_signals": []},
    )

    def _raise_research_err(**kwargs):
        raise MarketResearchUnavailableError("Tavily API failure")

    competitor_calls = []

    def _competitor_after_mo_failure(**kwargs):
        competitor_calls.append(kwargs)
        return CompetitorAnalysisResult(status="partial", limitations=["used initial web results"])

    monkeypatch.setattr(idea_routes, "analyze_market_opportunity", _raise_research_err)
    monkeypatch.setattr(idea_routes, "analyze_competitors", _competitor_after_mo_failure)

    resp = isolated_client.post(
        "/api/ideas/submit",
        json={"idea_text": "Automated invoice reminder platform for freelancers."},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["market_opportunity"] is None
    assert body["market_opportunity_status"] == "error"
    assert "Tavily API failure" in body["market_opportunity_error"]
    assert body["market_analysis"]["existing_solutions"] == []
    assert len(competitor_calls) == 1
    assert competitor_calls[0]["customer_segments"] is None
    assert competitor_calls[0]["recommended_target_segment"] is None
    assert competitor_calls[0]["existing_sources"] is None
    assert competitor_calls[0]["existing_web_results"] == []
    assert body["competitor_analysis_status"] == "partial"
    assert body["competitor_analysis_error"] is None


def test_api_market_opportunity_endpoint_returns_502_on_service_failure(isolated_client, monkeypatch):
    def _raise_groq_err(**kwargs):
        raise MarketAnalysisGenerationError("Groq returned invalid JSON.")

    monkeypatch.setattr(idea_routes, "analyze_market_opportunity", _raise_groq_err)

    resp = isolated_client.post(
        "/api/ideas/market-opportunity",
        json={
            "extracted_details": {
                "industry": "FinTech",
                "problem": "Freelancers wait too long for invoice payments.",
                "solution": "Automated invoice chasing.",
                "target_audience": "Independent designers",
            }
        },
    )
    assert resp.status_code == 502
    assert "Groq returned invalid JSON" in resp.json()["detail"]
