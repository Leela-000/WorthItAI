"""
Milestone 3 – Go-To-Market (GTM) Strategy Agent.

Generates a tailored, evidence-grounded 8-section launch and market-entry
strategy from Milestone 1 & 2 context (and optional MVP/SWOT inputs), reusing
existing Groq and Tavily configuration.
"""

import json
import logging
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

from pydantic import ValidationError

from agents.idea_extraction import (
    IdeaExtractionConfigError,
    _get_groq_client as _shared_get_groq_client,
)
from agents.web_search import (
    TavilySearchError,
    deduplicate_sources,
    normalize_tavily_item,
    search_web_detailed,
)
from gtm_module.schemas import GTMSourceReference, GTMStrategyResult

logger = logging.getLogger(__name__)

GROQ_MODEL = (os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b").strip()


class InvalidGTMInputError(ValueError):
    """Raised when startup details are missing or insufficient for GTM planning."""


class GTMConfigurationError(RuntimeError):
    """Raised when GROQ_API_KEY is missing or rejected."""


class GTMGenerationError(RuntimeError):
    """Raised when Groq fails or returns invalid GTM JSON."""


def _get_groq_client(llm_client: Optional[Any] = None) -> Any:
    if llm_client is not None:
        return llm_client
    try:
        return _shared_get_groq_client()
    except IdeaExtractionConfigError as exc:
        raise GTMConfigurationError(str(exc)) from exc
    except Exception as exc:
        raise GTMConfigurationError(f"Groq client initialization failed: {exc}") from exc


def _normalize_idea(extracted_details: Any) -> Dict[str, Any]:
    if not isinstance(extracted_details, dict):
        raise InvalidGTMInputError("extracted_details must be a dictionary.")

    cleaned = {
        "startup_name": str(extracted_details.get("startup_name") or "").strip() or "Unnamed Startup",
        "industry": str(extracted_details.get("industry") or "").strip() or "Not specified",
        "problem": str(extracted_details.get("problem") or "").strip(),
        "solution": str(extracted_details.get("solution") or "").strip(),
        "target_audience": str(
            extracted_details.get("target_audience")
            or extracted_details.get("target_customer")
            or ""
        ).strip(),
        "summary": str(
            extracted_details.get("summary")
            or extracted_details.get("idea_text")
            or ""
        ).strip(),
    }

    missing = [f for f in ("problem", "solution") if not cleaned[f]]
    if not cleaned["target_audience"]:
        missing.append("target_audience")
    if not cleaned["summary"]:
        missing.append("summary or idea_text")
    if missing:
        raise InvalidGTMInputError(
            f"Startup idea details are incomplete for GTM strategy: {', '.join(missing)}."
        )
    return cleaned


def _collect_gtm_sources(
    idea: Dict[str, Any],
    existing_sources: Optional[List[Dict[str, Any]]] = None,
    market_opportunity: Any = None,
    competitor_analysis: Any = None,
    search_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
) -> Tuple[List[Dict[str, Any]], List[str], bool]:
    """Reuse existing Milestone 2 sources first; query Tavily only when evidence is sparse."""
    collected: List[Dict[str, Any]] = []
    limitations: List[str] = []
    used_tavily = False

    def _add_raw(items: Any, default_query: str):
        if not isinstance(items, list):
            return
        for item in items:
            if isinstance(item, dict):
                norm = normalize_tavily_item(item, query=item.get("query") or default_query)
                if norm:
                    collected.append(norm)

    _add_raw(existing_sources, "Existing research sources")
    if isinstance(market_opportunity, dict):
        _add_raw(market_opportunity.get("sources"), "Market opportunity research")
    if isinstance(competitor_analysis, dict):
        _add_raw(competitor_analysis.get("sources"), "Competitor research")

    deduped = deduplicate_sources(collected)

    if len(deduped) < 2:
        executor = search_fn or search_web_detailed
        sol_words = " ".join(idea["solution"].split()[:8])
        aud_words = " ".join(idea["target_audience"].split()[:6])
        query = f"{sol_words} {aud_words} go-to-market customer acquisition channels pricing".strip()
        try:
            used_tavily = True
            results = executor(query, max_results=4, search_depth="basic")
            _add_raw(results, query)
            deduped = deduplicate_sources(collected)
        except TavilySearchError as exc:
            logger.warning("Optional GTM Tavily query failed: %s", exc)
            limitations.append(
                "Additional GTM web search was unavailable; strategy relies on provided startup and Milestone 2 context."
            )
        except Exception as exc:
            logger.warning("Unexpected GTM search failure (%s)", type(exc).__name__)
            limitations.append(
                "Additional GTM web search encountered an error; strategy relies on provided context."
            )

    if not deduped:
        limitations.append(
            "No external market research sources were supplied; GTM strategy recommendations are strategic assumptions requiring customer validation."
        )

    return deduped[:8], limitations, used_tavily


def _clip(value: Any, max_chars: int = 160) -> str:
    if not value:
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    return text if len(text) <= max_chars else text[: max_chars - 3].rstrip() + "..."


def _compact_swot(swot_analysis: Any) -> Optional[Dict[str, Any]]:
    """Keep only short SWOT bullets and risk titles — NEVER include raw sources."""
    if not isinstance(swot_analysis, dict) or not swot_analysis:
        return None
    raw = (
        swot_analysis.get("swot_risk_analysis")
        if isinstance(swot_analysis.get("swot_risk_analysis"), dict)
        else swot_analysis
    )

    def _findings(key: str) -> List[str]:
        out: List[str] = []
        for item in (raw.get(key) or [])[:3]:
            if isinstance(item, dict) and item.get("finding"):
                out.append(_clip(item["finding"], 100))
            elif isinstance(item, str) and item.strip():
                out.append(_clip(item, 100))
        return out

    risks = [
        {
            "risk": _clip(r.get("risk"), 100),
            "severity": r.get("severity"),
        }
        for r in (raw.get("risks") or [])[:3]
        if isinstance(r, dict) and r.get("risk")
    ]

    summary = {
        "strengths": _findings("strengths"),
        "weaknesses": _findings("weaknesses"),
        "opportunities": _findings("opportunities"),
        "threats": _findings("threats"),
        "risks": risks,
    }
    return summary if any(summary.values()) else None



def _summarize_context(
    idea: Dict[str, Any],
    market_overview: Any = None,
    market_demand: Any = None,
    market_size: Any = None,
    market_opportunity: Any = None,
    customer_segments: Any = None,
    recommended_target_segment: Any = None,
    competitor_analysis: Any = None,
    mvp_recommendations: Any = None,
    swot_analysis: Any = None,
) -> Dict[str, Any]:
    mo = market_opportunity if isinstance(market_opportunity, dict) else {}
    ov = market_overview if isinstance(market_overview, dict) else mo.get("market_overview") or {}
    md = market_demand if isinstance(market_demand, dict) else mo.get("market_demand") or {}
    ms = market_size if isinstance(market_size, dict) else mo.get("market_size") or {}
    segs = customer_segments if isinstance(customer_segments, list) else mo.get("customer_segments") or []
    rec_seg = (
        recommended_target_segment
        if isinstance(recommended_target_segment, dict)
        else mo.get("recommended_target_segment")
    )

    compact_idea = {
        "startup_name": _clip(idea.get("startup_name"), 80),
        "industry": _clip(idea.get("industry"), 60),
        "problem": _clip(idea.get("problem"), 180),
        "solution": _clip(idea.get("solution"), 180),
        "target_audience": _clip(idea.get("target_audience"), 140),
        "summary": _clip(idea.get("summary"), 180),
    }

    compact_segments = [
        {
            "segment_name": _clip(s.get("segment_name"), 70),
            "type": s.get("business_model_type"),
            "needs": [_clip(n, 70) for n in (s.get("needs") or [])[:2]],
            "pain_points": [_clip(p, 70) for p in (s.get("pain_points") or [])[:2]],
            "willingness_to_pay": _clip(
                (s.get("willingness_to_pay") or {}).get("assessment"), 80
            )
            if isinstance(s.get("willingness_to_pay"), dict)
            else None,
        }
        for s in segs[:3]
        if isinstance(s, dict)
    ]

    ca = competitor_analysis if isinstance(competitor_analysis, dict) else {}
    compact_comp = {
        "competitors": [
            {
                "company": _clip(c.get("company") or c.get("name"), 50),
                "type": c.get("competitor_type") or c.get("category"),
                "strengths": [_clip(x, 60) for x in (c.get("strengths") or [])[:2]],
                "weaknesses": [_clip(x, 60) for x in (c.get("weaknesses") or [])[:2]],
            }
            for c in (ca.get("competitors") or [])[:4]
            if isinstance(c, dict)
        ],
        "market_gaps": [
            _clip(g.get("gap") if isinstance(g, dict) else g, 90)
            for g in (ca.get("market_gaps") or [])[:2]
            if (isinstance(g, dict) and g.get("gap")) or isinstance(g, str)
        ],
        "differentiation_opportunities": [
            _clip(d.get("opportunity") if isinstance(d, dict) else d, 90)
            for d in (ca.get("differentiation_opportunities") or [])[:2]
            if (isinstance(d, dict) and d.get("opportunity")) or isinstance(d, str)
        ],
    }

    mvp_raw = (
        mvp_recommendations.get("recommendation_result")
        if isinstance(mvp_recommendations, dict)
        and isinstance(mvp_recommendations.get("recommendation_result"), dict)
        else mvp_recommendations
    )
    compact_mvp = None
    if isinstance(mvp_raw, dict):
        compact_mvp = {
            "mvp_objective": _clip(mvp_raw.get("mvp_objective"), 140),
            "core_features": [
                _clip(f.get("feature_name"), 60)
                for f in (mvp_raw.get("features") or [])[:5]
                if isinstance(f, dict) and f.get("feature_name")
            ],
        }

    ctx: Dict[str, Any] = {
        "startup": compact_idea,
        "market_overview": {
            "market_category": _clip(ov.get("market_category"), 70),
            "geographic_scope": _clip(ov.get("geographic_scope"), 50),
            "current_market_conditions": _clip(ov.get("current_market_conditions"), 150),
        },
        "market_demand": {
            "demand_summary": _clip(md.get("demand_summary"), 140),
            "customer_problems": [_clip(x, 80) for x in (md.get("existing_customer_problems") or [])[:2]],
            "adoption_barriers": [_clip(x, 80) for x in (md.get("adoption_barriers") or [])[:2]],
        },
        "market_size": {
            tier: (ms.get(tier) or {}).get("display_value")
            for tier in ("tam", "sam", "som")
            if isinstance(ms.get(tier), dict) and (ms.get(tier) or {}).get("display_value")
        },
        "customer_segments": compact_segments,
        "recommended_target_segment": {
            "segment_name": _clip(rec_seg.get("segment_name"), 70),
            "rationale": _clip(rec_seg.get("rationale"), 120),
        }
        if isinstance(rec_seg, dict) and rec_seg.get("segment_name")
        else None,
        "competitors_summary": compact_comp if compact_comp["competitors"] else None,
        "mvp_summary": compact_mvp,
        "swot_summary": _compact_swot(swot_analysis),
    }
    return {k: v for k, v in ctx.items() if v not in (None, {}, [])}

def _compact_sources_for_prompt(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [
        {
            "title": _clip(s.get("title"), 80),
            "url": s["url"],
            "content": _clip(s.get("content"), 200),
        }
        for s in sources[:4]
    ]


def _build_gtm_core_prompt(ctx: Dict[str, Any], sources: List[Dict[str, Any]]) -> str:
    schema = {
        "market_positioning": {
            "product_positioning": "str",
            "unique_value_proposition": "str",
            "customer_problem": "str",
            "main_differentiators": ["str"],
            "competitive_positioning": "str",
            "brand_messaging": "str",
            "positioning_statement": "For [target], who [need], [startup] is a [category] that [benefit] unlike [alternatives]...",
        },
        "first_customer_acquisition": {
            "recommended_initial_segment": "str",
            "ideal_early_adopter_profile": "str",
            "customer_characteristics": ["str"],
            "customer_pain_points": ["str"],
            "why_target_first": "str",
            "where_and_how_to_reach": ["str"],
            "initial_validation_approach": "str",
        },
        "customer_acquisition_channels": [
            {
                "channel": "e.g. Campus Partnerships / SEO / Direct Outreach / Online Communities",
                "target_audience": "str",
                "suitability_reason": "str",
                "implementation_approach": "str",
                "expected_benefits": "str",
                "cost_level": "Low|Medium|High",
                "priority": "High|Medium|Low",
                "success_metric": "str",
            }
        ],
        "marketing_strategy": {
            "marketing_objectives": ["str"],
            "core_messaging": "str",
            "content_themes": ["str"],
            "campaign_ideas": ["str"],
            "customer_engagement_approach": "str",
            "initial_launch_campaign": "str",
            "marketing_priorities": ["str"],
        },
    }

    return f"""
Create the first 4 sections of a practical, startup-specific Go-To-Market (GTM) strategy.
Never invent URLs, stats, or fake market facts. Base positioning and channels specifically on THIS startup's industry, customers, competitors, and MVP.

CONTEXT:
{json.dumps(ctx, ensure_ascii=False, separators=(",", ":"))}

SOURCES:
{json.dumps(_compact_sources_for_prompt(sources), ensure_ascii=False, separators=(",", ":"))}

RULES:
1. Select 4 to 5 most fitting customer_acquisition_channels (do NOT list every generic channel blindly); pick from relevant options such as SEO, Social media, Content marketing, Email marketing, Direct sales, Partnerships, Referrals, Online communities, Events, or Paid advertising based on the actual business model & budget reality.
2. Tailor every field specifically to {ctx["startup"]["startup_name"]} ({ctx["startup"]["industry"]}).
3. Keep descriptions clear, plain-English, and actionable.

Return valid JSON matching:
{json.dumps(schema, separators=(",", ":"))}
""".strip()


def _build_gtm_execution_prompt(
    ctx: Dict[str, Any],
    core_summary: Dict[str, Any],
) -> str:
    schema = {
        "launch_roadmap": {
            "pre_launch": {
                "phase_label": "Pre-Launch (Days 1-30)",
                "timeline": "Days 1-30",
                "objectives": ["str"],
                "activities": ["str"],
                "tasks": ["str"],
                "deliverables": ["str"],
                "priority": "High",
                "success_criteria": ["str"],
            },
            "launch": {
                "phase_label": "Launch (Days 31-60)",
                "timeline": "Days 31-60",
                "objectives": ["str"],
                "activities": ["str"],
                "tasks": ["str"],
                "deliverables": ["str"],
                "priority": "High",
                "success_criteria": ["str"],
            },
            "post_launch": {
                "phase_label": "Post-Launch & Iteration (Days 61-90)",
                "timeline": "Days 61-90",
                "objectives": ["str"],
                "activities": ["str"],
                "tasks": ["str"],
                "deliverables": ["str"],
                "priority": "Medium",
                "success_criteria": ["str"],
            },
        },
        "budget_and_resources": {
            "budget_categories": [
                {"category": "str", "suggested_allocation": "e.g. 35% (planning estimate)", "rationale": "str"}
            ],
            "human_resources": ["str"],
            "technical_resources": ["str"],
            "low_cost_alternatives": ["str"],
            "assumptions": ["str"],
            "estimate_disclaimer": "Planning estimates and assumptions only; not verified market cost quotes.",
        },
        "kpis_and_measurement": [
            {
                "metric": "e.g. Customer Acquisition Cost (CAC)",
                "meaning": "plain-English definition",
                "why_it_matters": "str",
                "how_to_measure": "str",
                "monitoring_frequency": "Weekly|Bi-weekly|Monthly",
            }
        ],
        "risks_and_contingency": [
            {
                "category": "Market Entry|Customer Acquisition|Budget|Competition",
                "risk": "str",
                "evidence_basis": "Source-backed observation OR Assumption requiring validation",
                "mitigation_strategy": "str",
                "contingency_action": "str",
            }
        ],
        "assumptions": ["str"],
        "limitations": ["str"],
    }

    return f"""
Create the execution, roadmap, budget, KPI, and risk sections of the Go-To-Market (GTM) strategy for {ctx["startup"]["startup_name"]}.
Clearly label budget allocations as planning estimates/assumptions. Do NOT invent fake performance numbers or exact currency costs as facts.

CONTEXT:
{json.dumps(ctx, ensure_ascii=False, separators=(",", ":"))}

SELECTED POSITIONING & CHANNELS:
{json.dumps(core_summary, ensure_ascii=False, separators=(",", ":"))}

RULES:
1. launch_roadmap: Practical 30/60/90-day plan divided into pre_launch, launch, and post_launch with concrete tasks, deliverables, and success_criteria.
2. budget_and_resources: 4-5 budget categories using % allocation or qualitative tiers (Low/Moderate), human/technical resources, and practical low_cost_alternatives.
3. kpis_and_measurement: Include 6-8 relevant KPIs covering CAC, conversion rate, traffic, leads, activation, retention, LTV (where measurable), ROI, and customer feedback without inventing target actuals.
4. risks_and_contingency: Cover market-entry, customer acquisition, budget, and competition risks (using SWOT/competitor context if present), marking whether each is source-backed or an assumption.

Return valid JSON matching:
{json.dumps(schema, separators=(",", ":"))}
""".strip()


def _extract_json_payload(raw_text: str) -> Dict[str, Any]:
    if not raw_text or not isinstance(raw_text, str):
        raise GTMGenerationError("Groq returned an empty GTM response.")

    cleaned = raw_text.strip()
    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    candidate = fenced.group(1) if fenced else None
    if not candidate:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = cleaned[start : end + 1]

    if candidate:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise GTMGenerationError("Groq returned malformed GTM JSON.") from exc

    raise GTMGenerationError("Groq GTM response did not contain a valid JSON object.")


def _call_groq_json(client: Any, system_content: str, prompt: str, max_retries: int = 1) -> str:
    model_name = (os.getenv("GROQ_MODEL") or GROQ_MODEL).strip()
    for attempt in range(max_retries + 1):
        try:
            kwargs: Dict[str, Any] = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.25,
                "max_completion_tokens": 1600,
                "response_format": {"type": "json_object"},
            }
            if "gpt-oss" in model_name.lower():
                kwargs["reasoning_effort"] = "low"
            response = client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        except Exception as exc:
            err_lower = str(exc).lower()
            status_code = getattr(exc, "status_code", None)
            is_too_large = status_code == 413 or "request too large" in err_lower or "413" in err_lower
            is_tpd = "tokens per day" in err_lower or "tpd" in err_lower
            is_tpm = (
                not is_too_large
                and not is_tpd
                and ("tokens per minute" in err_lower or "rate_limit" in err_lower or status_code == 429)
            )
            if is_tpm and attempt < max_retries:
                time.sleep(5.0)
                continue
            logger.error("GTM Groq request failed (status=%s, type=%s)", status_code, type(exc).__name__)
            if "authentication" in err_lower or "invalid api key" in err_lower:
                raise GTMConfigurationError("Groq API authentication failed. Please verify GROQ_API_KEY.") from exc
            if is_too_large:
                raise GTMGenerationError(
                    "Go-To-Market input context was too large for the AI model limit. Please try again."
                ) from exc
            if is_tpd or is_tpm:
                raise GTMGenerationError(
                    "Go-To-Market generation is temporarily unavailable because the AI service reached its usage limit. Please try again later."
                ) from exc
            raise GTMGenerationError(
                "AI Go-To-Market generation could not be completed right now. Please try again later."
            ) from exc


def _norm_enum(val: Any, allowed: Tuple[str, ...], default: str) -> str:
    if isinstance(val, str):
        stripped = val.strip()
        for opt in allowed:
            if stripped.lower() == opt.lower():
                return opt
    return default


def _as_str(val: Any, default: str = "") -> str:
    if val is None:
        return default
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, list):
        return "; ".join(_as_str(item) for item in val if item is not None and _as_str(item))
    if isinstance(val, dict):
        return "; ".join(f"{k}: {_as_str(v)}" for k, v in val.items() if v is not None and _as_str(v))
    return str(val).strip()


def _as_str_list(val: Any) -> List[str]:
    if val is None:
        return []
    if isinstance(val, list):
        out = []
        for item in val:
            s = _as_str(item)
            if s:
                out.append(s)
        return out
    s = _as_str(val)
    return [s] if s else []


def _normalize_gtm_payload(parsed: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(parsed)

    if isinstance(data.get("market_positioning"), dict):
        mp = dict(data["market_positioning"])
        for k in (
            "product_positioning",
            "unique_value_proposition",
            "customer_problem",
            "competitive_positioning",
            "brand_messaging",
            "positioning_statement",
        ):
            mp[k] = _as_str(mp.get(k))
        mp["main_differentiators"] = _as_str_list(mp.get("main_differentiators"))
        data["market_positioning"] = mp

    if isinstance(data.get("first_customer_acquisition"), dict):
        fca = dict(data["first_customer_acquisition"])
        for k in (
            "recommended_initial_segment",
            "ideal_early_adopter_profile",
            "why_target_first",
            "initial_validation_approach",
        ):
            fca[k] = _as_str(fca.get(k))
        for k in ("customer_characteristics", "customer_pain_points", "where_and_how_to_reach"):
            fca[k] = _as_str_list(fca.get(k))
        data["first_customer_acquisition"] = fca

    if isinstance(data.get("customer_acquisition_channels"), list):
        chans = []
        for ch in data["customer_acquisition_channels"]:
            if not isinstance(ch, dict) or not ch.get("channel"):
                continue
            chans.append({
                "channel": _as_str(ch.get("channel")),
                "target_audience": _as_str(ch.get("target_audience")),
                "suitability_reason": _as_str(ch.get("suitability_reason")),
                "implementation_approach": _as_str(ch.get("implementation_approach")),
                "expected_benefits": _as_str(ch.get("expected_benefits")),
                "cost_level": _norm_enum(ch.get("cost_level"), ("Low", "Medium", "High"), "Medium"),
                "priority": _norm_enum(ch.get("priority"), ("High", "Medium", "Low"), "Medium"),
                "success_metric": _as_str(ch.get("success_metric")),
            })
        data["customer_acquisition_channels"] = chans

    if isinstance(data.get("marketing_strategy"), dict):
        ms = dict(data["marketing_strategy"])
        for k in ("core_messaging", "customer_engagement_approach", "initial_launch_campaign"):
            ms[k] = _as_str(ms.get(k))
        for k in ("marketing_objectives", "content_themes", "campaign_ideas", "marketing_priorities"):
            ms[k] = _as_str_list(ms.get(k))
        data["marketing_strategy"] = ms

    if isinstance(data.get("launch_roadmap"), dict):
        rm = dict(data["launch_roadmap"])
        for phase in ("pre_launch", "launch", "post_launch"):
            if isinstance(rm.get(phase), dict):
                p = dict(rm[phase])
                p["phase_label"] = _as_str(p.get("phase_label"))
                p["timeline"] = _as_str(p.get("timeline"))
                p["priority"] = _norm_enum(p.get("priority"), ("High", "Medium", "Low"), "Medium")
                for lk in ("objectives", "activities", "tasks", "deliverables", "success_criteria"):
                    p[lk] = _as_str_list(p.get(lk))
                rm[phase] = p
        data["launch_roadmap"] = rm

    if isinstance(data.get("budget_and_resources"), dict):
        br = dict(data["budget_and_resources"])
        if isinstance(br.get("budget_categories"), list):
            cats = []
            for item in br["budget_categories"]:
                if isinstance(item, dict) and item.get("category"):
                    cats.append({
                        "category": _as_str(item.get("category")),
                        "suggested_allocation": _as_str(item.get("suggested_allocation")),
                        "rationale": _as_str(item.get("rationale")),
                    })
                elif isinstance(item, str) and item.strip():
                    cats.append({"category": item.strip(), "suggested_allocation": "Estimate", "rationale": ""})
            br["budget_categories"] = cats
        for lk in ("human_resources", "technical_resources", "low_cost_alternatives", "assumptions"):
            br[lk] = _as_str_list(br.get(lk))
        if br.get("estimate_disclaimer") is not None:
            br["estimate_disclaimer"] = _as_str(br.get("estimate_disclaimer"))
        data["budget_and_resources"] = br

    if isinstance(data.get("kpis_and_measurement"), list):
        kpis = []
        for kpi in data["kpis_and_measurement"]:
            if isinstance(kpi, dict) and kpi.get("metric"):
                kpis.append({
                    "metric": _as_str(kpi.get("metric")),
                    "meaning": _as_str(kpi.get("meaning")),
                    "why_it_matters": _as_str(kpi.get("why_it_matters")),
                    "how_to_measure": _as_str(kpi.get("how_to_measure")),
                    "monitoring_frequency": _as_str(kpi.get("monitoring_frequency")),
                })
        data["kpis_and_measurement"] = kpis

    if isinstance(data.get("risks_and_contingency"), list):
        risks = []
        for rk in data["risks_and_contingency"]:
            if isinstance(rk, dict) and rk.get("risk"):
                risks.append({
                    "category": _as_str(rk.get("category"), "Market Entry"),
                    "risk": _as_str(rk.get("risk")),
                    "evidence_basis": _as_str(rk.get("evidence_basis"), "Assumption requiring validation"),
                    "mitigation_strategy": _as_str(rk.get("mitigation_strategy")),
                    "contingency_action": _as_str(rk.get("contingency_action")),
                })
        data["risks_and_contingency"] = risks

    for lk in ("assumptions", "limitations"):
        data[lk] = _as_str_list(data.get(lk))

    return data


def generate_gtm_strategy(
    extracted_details: Any,
    market_overview: Any = None,
    market_demand: Any = None,
    market_size: Any = None,
    market_opportunity: Any = None,
    customer_segments: Any = None,
    recommended_target_segment: Any = None,
    competitor_analysis: Any = None,
    mvp_recommendations: Any = None,
    swot_analysis: Any = None,
    existing_sources: Optional[List[Dict[str, Any]]] = None,
    search_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    llm_client: Optional[Any] = None,
) -> GTMStrategyResult:
    """
    Generate a structured, evidence-grounded Go-To-Market strategy for a startup idea.
    """
    idea = _normalize_idea(extracted_details)

    sources, search_limitations, used_tavily = _collect_gtm_sources(
        idea=idea,
        existing_sources=existing_sources,
        market_opportunity=market_opportunity,
        competitor_analysis=competitor_analysis,
        search_fn=search_fn,
    )

    ctx = _summarize_context(
        idea=idea,
        market_overview=market_overview,
        market_demand=market_demand,
        market_size=market_size,
        market_opportunity=market_opportunity,
        customer_segments=customer_segments,
        recommended_target_segment=recommended_target_segment,
        competitor_analysis=competitor_analysis,
        mvp_recommendations=mvp_recommendations,
        swot_analysis=swot_analysis,
    )

    client = _get_groq_client(llm_client)

    # Pass 1: Positioning, First Customer Acquisition, Channels, Marketing Strategy
    core_prompt = _build_gtm_core_prompt(ctx, sources)
    core_raw = _call_groq_json(
        client=client,
        system_content=(
            "You are a senior startup Go-To-Market strategist. "
            "Respond strictly with valid JSON matching the requested schema. "
            "Never fabricate source URLs or statistics."
        ),
        prompt=core_prompt,
    )
    core_parsed = _extract_json_payload(core_raw)

    required_core = (
        "market_positioning",
        "first_customer_acquisition",
        "customer_acquisition_channels",
        "marketing_strategy",
    )
    missing_core = [k for k in required_core if not core_parsed.get(k)]
    if len(missing_core) >= 3:
        raise GTMGenerationError(
            f"AI GTM response missed core strategy sections: {', '.join(missing_core)}."
        )

    core_summary = {
        "positioning_statement": (core_parsed.get("market_positioning") or {}).get("positioning_statement")
        if isinstance(core_parsed.get("market_positioning"), dict)
        else "",
        "initial_segment": (core_parsed.get("first_customer_acquisition") or {}).get("recommended_initial_segment")
        if isinstance(core_parsed.get("first_customer_acquisition"), dict)
        else "",
        "channels": [
            c.get("channel")
            for c in (core_parsed.get("customer_acquisition_channels") or [])
            if isinstance(c, dict) and c.get("channel")
        ],
    }

    # Pass 2: Launch Roadmap (30/60/90), Budget & Resources, KPIs, Risks & Contingency
    status = "completed"
    exec_parsed: Dict[str, Any] = {}
    try:
        exec_prompt = _build_gtm_execution_prompt(ctx, core_summary)
        exec_raw = _call_groq_json(
            client=client,
            system_content=(
                "You are a senior startup launch planner. "
                "Respond strictly with valid JSON matching the requested schema. "
                "Clearly label estimates and assumptions."
            ),
            prompt=exec_prompt,
        )
        exec_parsed = _extract_json_payload(exec_raw)
    except Exception as exc:
        logger.warning("Secondary GTM execution pass failed (%s); returning partial GTM.", type(exc).__name__)
        status = "partial"
        search_limitations.append(
            "Launch roadmap, budget, KPIs, or risk sections could not be fully generated on this attempt; retry to complete them."
        )

    combined = {
        "status": status,
        "startup_name": idea["startup_name"],
        "industry": idea["industry"],
        **core_parsed,
        **exec_parsed,
        "used_additional_web_research": used_tavily,
    }

    combined_lims = list(
        dict.fromkeys(
            [
                *search_limitations,
                *(exec_parsed.get("limitations") if isinstance(exec_parsed.get("limitations"), list) else []),
            ]
        )
    )
    combined["limitations"] = combined_lims

    normalized = _normalize_gtm_payload(combined)
    normalized["sources"] = [
        GTMSourceReference(
            title=s["title"],
            url=s["url"],
            source=s.get("source"),
            published_date=s.get("published_date"),
        ).model_dump()
        for s in sources
    ]

    try:
        return GTMStrategyResult.model_validate(normalized)
    except ValidationError as exc:
        logger.warning("GTM schema validation failed (%s errors): %s", exc.error_count(), exc.errors()[:3])
        raise GTMGenerationError(
            "AI returned Go-To-Market data that failed schema validation."
        ) from exc
