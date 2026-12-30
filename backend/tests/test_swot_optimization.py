import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import Base  # noqa: E402
from main import app  # noqa: E402
from models import Idea, SwotRiskAnalysis  # noqa: E402
from routes import idea_routes  # noqa: E402
from agents import swot_risk_analysis as swot_agent  # noqa: E402


SAMPLE_IDEA = {
    "startup_name": "GridWise",
    "industry": "CleanTech SaaS",
    "problem": "Small factories waste electricity due to peak-hour demand spikes.",
    "solution": "Automated solar and battery load shifting software for SME factories.",
    "target_audience": "Small manufacturing plants in India",
    "summary": "AI energy scheduling software helping SME factories reduce peak demand electricity charges.",
    "idea_text": "An extremely long repeated idea text description " * 20,
}

SAMPLE_SOURCES = [
    {
        "title": "SME Factories Face Peak Electricity Tariff Increases",
        "url": "https://example.org/energy-tariffs",
        "content": (
            "Small manufacturing plants in India report rising peak-hour electricity tariffs "
            "and high upfront battery storage costs. Automated solar load shifting software "
            "reduces peak demand charges while improving grid stability."
        ),
    },
    {
        "title": "CleanTech Adoption Barriers in Manufacturing",
        "url": "https://example.org/cleantech-barriers",
        "content": (
            "Regulatory approvals for solar battery interconnection can delay deployments. "
            "Established energy management vendors compete aggressively with bundled hardware "
            "contracts for manufacturing plants."
        ),
    },
]

SAMPLE_COMPETITOR_PAYLOAD = {
    "status": "completed",
    "competitors": [
        {
            "company": "PowerGridPro",
            "competitor_type": "Direct",
            "description": "Bundled industrial energy monitoring hardware and software.",
            "strengths": ["Enterprise partnerships"],
            "weaknesses": ["High upfront cost for SMEs"],
            "source_urls": ["https://example.org/cleantech-barriers"],
        }
    ],
    "market_gaps": [{"gap": "Software-only scheduling for SME factories"}],
    "differentiation_opportunities": [{"opportunity": "Low-cost load shifting without proprietary hardware"}],
    "sources": SAMPLE_SOURCES,
}


def _valid_swot_json():
    return {
        "status": "completed",
        "strengths": [
            {
                "finding": "Automated solar load shifting reduces peak demand charges",
                "explanation": "Automated solar load shifting software reduces peak demand charges for small manufacturing plants.",
                "evidence_sources": [{"title": "Energy Tariffs", "url": "https://example.org/energy-tariffs"}],
            }
        ],
        "weaknesses": [
            {
                "finding": "High upfront battery storage costs slow adoption",
                "explanation": "Small manufacturing plants face high upfront battery storage costs.",
                "evidence_sources": [{"title": "Energy Tariffs", "url": "https://example.org/energy-tariffs"}],
            }
        ],
        "opportunities": [
            {
                "finding": "Rising peak-hour electricity tariffs drive demand",
                "explanation": "Small manufacturing plants in India report rising peak-hour electricity tariffs.",
                "evidence_sources": [{"title": "Energy Tariffs", "url": "https://example.org/energy-tariffs"}],
            }
        ],
        "threats": [
            {
                "finding": "Established energy management vendors compete aggressively",
                "explanation": "Established energy management vendors offer bundled hardware contracts.",
                "evidence_sources": [{"title": "CleanTech Barriers", "url": "https://example.org/cleantech-barriers"}],
            }
        ],
        "risks": [
            {
                "risk": "Regulatory approvals for solar battery interconnection delay deployments",
                "category": "regulatory",
                "likelihood": "Medium",
                "impact": "High",
                "severity": "High",
                "mitigation": "Plan interconnection timelines early with local utilities.",
                "evidence_sources": [{"title": "CleanTech Barriers", "url": "https://example.org/cleantech-barriers"}],
            }
        ],
        "recommendations": [
            {
                "title": "Start with peak tariff monitoring",
                "action": "Focus early pilots on factories facing rising peak-hour electricity tariffs.",
                "priority": "High",
            }
        ],
        "limitations": [],
    }


def _make_db_override():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def _override():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    return TestingSession, _override


def test_swot_prompt_is_token_optimized_and_compatible_with_competitor_agent():
    captured_kwargs = {}

    class _Completions:
        def create(self, **kwargs):
            captured_kwargs.update(kwargs)
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(_valid_swot_json())))]
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
    result = swot_agent.analyze_swot_risk(
        extracted_details=SAMPLE_IDEA,
        competitor_analysis=SAMPLE_COMPETITOR_PAYLOAD,
        existing_sources=SAMPLE_SOURCES,
        llm_client=fake_client,
    )

    assert result.strengths and result.risks
    assert captured_kwargs["max_completion_tokens"] == swot_agent.MAX_COMPLETION_TOKENS
    assert captured_kwargs["max_completion_tokens"] <= 2500
    assert captured_kwargs.get("reasoning_effort") == "low"

    prompt = captured_kwargs["messages"][1]["content"]
    # No pretty-printed indent=2 bloat and no duplicated idea_text when structured fields exist
    assert "\n  \"" not in prompt
    assert "extremely long repeated idea text" not in prompt
    assert "PowerGridPro" in prompt
    assert swot_agent.estimate_prompt_tokens(prompt) < 2200


def test_swot_rate_limit_does_not_retry_and_hides_raw_error():
    calls = []

    class FakeRateLimitError(Exception):
        status_code = 429

    class _Completions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            raise FakeRateLimitError(
                "Error code: 429 - Rate limit reached for model openai/gpt-oss-120b "
                "in organization org_SECRET123456 service tier on_demand on tokens per day (TPD): "
                "Limit 200000, Used 198113, Requested 7007"
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
    with pytest.raises(swot_agent.SwotRateLimitError) as exc_info:
        swot_agent.analyze_swot_risk(
            extracted_details=SAMPLE_IDEA,
            existing_sources=SAMPLE_SOURCES,
            llm_client=fake_client,
        )

    assert len(calls) == 1  # ZERO immediate retries
    msg = str(exc_info.value)
    assert "usage limit" in msg.lower()
    assert "org_SECRET" not in msg
    assert "200000" not in msg
    assert "198113" not in msg


def test_swot_uses_explicit_fallback_model_on_429(monkeypatch):
    monkeypatch.setenv("SWOT_FALLBACK_MODEL", "llama-3.3-70b-versatile")
    calls = []

    class FakeRateLimitError(Exception):
        status_code = 429

    class _Completions:
        def create(self, **kwargs):
            calls.append(kwargs["model"])
            if kwargs["model"] == swot_agent.GROQ_MODEL:
                raise FakeRateLimitError("429 TPD limit reached")
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(_valid_swot_json())))]
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
    result = swot_agent.analyze_swot_risk(
        extracted_details=SAMPLE_IDEA,
        existing_sources=SAMPLE_SOURCES,
        llm_client=fake_client,
    )

    assert calls == [swot_agent.GROQ_MODEL, "llama-3.3-70b-versatile"]
    assert result.strengths
    assert any("fallback model" in note.lower() for note in result.limitations)


def test_swot_api_handles_429_validation_error_cache_and_legacy_sanitization(monkeypatch):
    TestingSession, db_override = _make_db_override()
    app.dependency_overrides[idea_routes.get_db] = db_override

    try:
        with TestingSession() as db:
            idea = Idea(
                idea_text=SAMPLE_IDEA["summary"],
                startup_name=SAMPLE_IDEA["startup_name"],
                industry=SAMPLE_IDEA["industry"],
                problem=SAMPLE_IDEA["problem"],
                solution=SAMPLE_IDEA["solution"],
                target_audience=SAMPLE_IDEA["target_audience"],
                summary=SAMPLE_IDEA["summary"],
            )
            db.add(idea)
            db.commit()
            db.refresh(idea)
            idea_id = idea.id

        with TestClient(app) as client:
            # 1. Incomplete input -> 400
            bad = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"extracted_details": {"startup_name": "X"}},
            )
            assert bad.status_code == 400

            # 2. Rate-limit error -> 429 with clean message
            def _raise_429(**kwargs):
                raise swot_agent.SwotRateLimitError(swot_agent.RATE_LIMIT_USER_MESSAGE)

            monkeypatch.setattr(idea_routes, "analyze_swot_risk", _raise_429)
            limited = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"idea_id": idea_id, "extracted_details": SAMPLE_IDEA},
            )
            assert limited.status_code == 429
            assert "usage limit" in limited.json()["detail"].lower()
            assert "org_" not in limited.text

            # 3. Unexpected error -> 500 clean generic message
            def _raise_boom(**kwargs):
                raise ZeroDivisionError("internal secret traceback")

            monkeypatch.setattr(idea_routes, "analyze_swot_risk", _raise_boom)
            boom = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"idea_id": idea_id, "extracted_details": SAMPLE_IDEA},
            )
            assert boom.status_code == 500
            assert "internal secret" not in boom.text

            # 4. Success saves result and subsequent call reuses cache (0 agent calls)
            call_count = {"n": 0}

            def _succeed(**kwargs):
                call_count["n"] += 1
                return swot_agent.SwotRiskAnalysisResult.model_validate({
                    **_valid_swot_json(),
                    "sources": [],
                })

            monkeypatch.setattr(idea_routes, "analyze_swot_risk", _succeed)
            ok1 = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"idea_id": idea_id, "extracted_details": SAMPLE_IDEA},
            )
            assert ok1.status_code == 200
            assert ok1.json()["reused_cached"] is False
            assert call_count["n"] == 1

            ok2 = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"idea_id": idea_id, "extracted_details": SAMPLE_IDEA, "force_refresh": False},
            )
            assert ok2.status_code == 200
            assert ok2.json()["reused_cached"] is True
            assert call_count["n"] == 1  # Reused saved result!

            # 5. Legacy raw 429 DB error is sanitized on GET /api/ideas/{id}
            with TestingSession() as db:
                db.add(
                    SwotRiskAnalysis(
                        idea_id=idea_id,
                        status="error",
                        result_json=None,
                        error_message="Error code: 429 - org_XYZ rate limit reached tokens per day (TPD)",
                    )
                )
                db.commit()

            fetched = client.get(f"/api/ideas/{idea_id}")
            assert fetched.status_code == 200
            err_msg = fetched.json()["swot_risk_analysis_error"]
            assert "org_XYZ" not in err_msg
            assert "usage limit" in err_msg.lower()
    finally:
        app.dependency_overrides.pop(idea_routes.get_db, None)


def test_swot_preserves_rich_competitor_context_and_unicode_grounding():
    comp_payload = {
        "status": "partial",  # competitor_agent marks partial when validation_required=True
        "competitors": [
            {
                "company": "Provider",
                "competitor_type": "Direct",
                "description": "India\u2011based mobile marketplace for student hostels and PGs.",
                "target_customers": "College students",
                "strengths": ["Verified listings"],
                "weaknesses": ["Limited parental tools"],
                "pricing": {"pricing_details": "Commission-based bookings"},
                "source_urls": ["https://example.org/provider"],
            },
            {
                "company": "Roomers Bay",
                "competitor_type": "Direct",
                "description": "Online hostel and PG booking platform.",
                "target_customers": "Students near colleges",
                "strengths": ["Simple booking"],
                "weaknesses": ["No safety ratings"],
                "source_urls": ["https://example.org/roomers"],
            },
        ],
        "comparison": [
            {"competitor": "Provider", "positioning": "Bundled student housing and services"}
        ],
        "market_gaps": [
            {
                "gap": "Limited parental monitoring tools",
                "validation_required": True,
                "source_urls": ["https://example.org/provider"],
            }
        ],
        "differentiation_opportunities": [
            {
                "opportunity": "Parental safety alerts and payment dashboard",
                "validation_required": True,
            }
        ],
        "sources": [
            {
                "title": "Provider Profile",
                "url": "https://example.org/provider",
                "content": "India\u2011based marketplace offering verified hostel listings, EMI options, and student booking near colleges.",
            },
            {
                "title": "Roomers Bay",
                "url": "https://example.org/roomers",
                "content": "Online hostel and PG booking platform with student room listings near colleges and parental safety demand.",
            },
        ],
    }

    captured = {}

    class _Completions:
        def create(self, **kwargs):
            captured.update(kwargs)
            payload = {
                "status": "completed",
                "strengths": [
                    {
                        "finding": "Verified hostel booking with EMI options supports SaaS and B2C growth",
                        "explanation": "Marketplace offers verified hostel listings and EMI options near colleges.",
                        "evidence_sources": [{"title": "Provider Profile", "url": "https://example.org/provider"}],
                    }
                ],
                "weaknesses": [],
                "opportunities": [],
                "threats": [
                    {
                        "finding": "Provider and Roomers Bay already serve student hostel bookings",
                        "explanation": "Established platforms operate online hostel booking near colleges.",
                        "evidence_sources": [{"title": "Roomers Bay", "url": "https://example.org/roomers"}],
                    }
                ],
                "risks": [],
                "recommendations": [
                    {
                        "title": "Differentiate with parental KPI tracking",
                        "action": "Add safety alerts and payment tracking targeting parents.",
                        "priority": "High",
                    }
                ],
                "limitations": [],
            }
            return SimpleNamespace(
                choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=_Completions()))
    idea = {
        "startup_name": "CampusStay",
        "industry": "EdTech/Real Estate",
        "problem": "Students struggle to locate safe, affordable hostels near colleges.",
        "solution": "Verified hostel and PG booking platform with reviews.",
        "target_audience": "College students and parents",
        "summary": "Student housing marketplace near colleges.",
    }
    res = swot_agent.analyze_swot_risk(
        extracted_details=idea,
        competitor_analysis=comp_payload,
        existing_sources=comp_payload["sources"],
        llm_client=fake_client,
    )

    assert len(res.strengths) == 1
    assert len(res.threats) == 1
    assert len(res.recommendations) == 1  # Not dropped due to KPI acronym!
    prompt = captured["messages"][1]["content"]
    assert "Provider" in prompt and "Roomers Bay" in prompt
    assert "Limited parental monitoring tools" in prompt
    assert "Bundled student housing and services" in prompt
    assert '"data_completeness":"complete"' in prompt
    # Honest note explains validation caveat rather than falsely saying "Competitor analysis status is partial"
    assert not any("competitor analysis status is partial" in n.lower() for n in res.limitations)
    assert any("2 competitors" in n.lower() for n in res.limitations)


def test_swot_api_loads_saved_competitor_when_request_omits_it(monkeypatch):
    TestingSession, db_override = _make_db_override()
    app.dependency_overrides[idea_routes.get_db] = db_override
    captured_comp = {}

    try:
        from models import CompetitorAnalysis
        with TestingSession() as db:
            idea = Idea(
                idea_text=SAMPLE_IDEA["summary"],
                startup_name=SAMPLE_IDEA["startup_name"],
                industry=SAMPLE_IDEA["industry"],
                problem=SAMPLE_IDEA["problem"],
                solution=SAMPLE_IDEA["solution"],
                target_audience=SAMPLE_IDEA["target_audience"],
                summary=SAMPLE_IDEA["summary"],
            )
            db.add(idea)
            db.commit()
            db.refresh(idea)
            idea_id = idea.id

            db.add(
                CompetitorAnalysis(
                    idea_id=idea_id,
                    status="partial",
                    result_json=json.dumps(SAMPLE_COMPETITOR_PAYLOAD),
                )
            )
            db.commit()

        def _capture_swot(**kwargs):
            captured_comp["ctx"] = kwargs.get("competitor_analysis")
            return swot_agent.SwotRiskAnalysisResult.model_validate({**_valid_swot_json(), "sources": []})

        monkeypatch.setattr(idea_routes, "analyze_swot_risk", _capture_swot)
        with TestClient(app) as client:
            resp = client.post(
                "/api/ideas/swot-risk-analysis",
                json={"idea_id": idea_id, "extracted_details": SAMPLE_IDEA, "competitor_analysis": None},
            )
            assert resp.status_code == 200
            assert isinstance(captured_comp["ctx"], dict)
            assert captured_comp["ctx"]["competitors"][0]["company"] == "PowerGridPro"
    finally:
        app.dependency_overrides.pop(idea_routes.get_db, None)


def test_swot_marks_incomplete_competitor_context_honestly():
    ctx, note = swot_agent._normalize_competitor_context({"status": "completed", "competitors": []})
    assert note is None
    assert ctx["data_completeness"] == "unavailable"
    notes, incomplete = swot_agent._upstream_notes(None, ctx)
    assert incomplete is True
    assert any("no verified competitors" in n.lower() for n in notes)
