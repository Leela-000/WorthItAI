"""
Milestone 2 â€“ Market Opportunity and Customer Segmentation Agent.

Independent agent interface designed for WorthIt AI's orchestration pipeline
and compatible with sequential execution alongside the Competitor Discovery
and Comparison Agent.
"""

import json
import logging
import os
import re
from urllib.parse import urlsplit, urlunsplit
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from dotenv import load_dotenv
from groq import Groq
from pydantic import ValidationError

from agents.web_search import (
    TavilySearchError,
    deduplicate_sources,
    normalize_tavily_item,
    search_web_detailed,
)
from schemas import (
    ExtractedIdeaInput,
    MarketMetricEstimate,
    MarketOpportunityResult,
    MarketOverview,
    MarketDemand,
    MarketSize,
    ResearchSource,
)

logger = logging.getLogger(__name__)

# Load environment variables from backend/.env
env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_TIMEOUT_SECONDS = 60.0


class InvalidIdeaInputError(ValueError):
    """Raised when extracted startup idea details are missing or insufficient to research."""


class MarketResearchUnavailableError(RuntimeError):
    """Raised when external Tavily research fails completely and no sources are available."""


class MarketAnalysisGenerationError(RuntimeError):
    """Raised when Groq analysis fails, times out, or returns invalid JSON/schema."""


def _get_groq_client(llm_client: Optional[Any] = None) -> Any:
    if llm_client is not None:
        return llm_client
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise MarketAnalysisGenerationError("Groq API key is not configured.")
    return Groq(api_key=api_key, timeout=GROQ_TIMEOUT_SECONDS)


def _clean_text(value: Optional[str], max_words: int = 12) -> str:
    if not value:
        return ""
    cleaned = re.sub(r"\s+", " ", str(value)).strip()
    words = cleaned.split(" ")
    if len(words) > max_words:
        return " ".join(words[:max_words])
    return cleaned


def normalize_extracted_idea(extracted_details: Any) -> ExtractedIdeaInput:
    """Normalize dict or ExtractedIdeaInput and validate minimum required signal."""
    if isinstance(extracted_details, ExtractedIdeaInput):
        idea = extracted_details
    elif isinstance(extracted_details, dict):
        idea = ExtractedIdeaInput(
            startup_name=extracted_details.get("startup_name") or extracted_details.get("name"),
            industry=extracted_details.get("industry"),
            problem=extracted_details.get("problem"),
            solution=extracted_details.get("solution"),
            target_audience=extracted_details.get("target_audience") or extracted_details.get("audience"),
            summary=extracted_details.get("summary"),
            idea_text=extracted_details.get("idea_text"),
        )
    else:
        raise InvalidIdeaInputError("Extracted idea details must be a dictionary or ExtractedIdeaInput.")

    meaningful_parts = [
        (idea.industry or "").strip(),
        (idea.problem or "").strip(),
        (idea.solution or "").strip(),
        (idea.target_audience or "").strip(),
        (idea.summary or "").strip(),
        (idea.idea_text or "").strip(),
    ]
    combined_length = sum(len(part) for part in meaningful_parts)
    if combined_length < 15:
        raise InvalidIdeaInputError(
            "Startup idea details are empty or too incomplete to run market opportunity research."
        )
    return idea


def build_market_research_queries(idea: ExtractedIdeaInput) -> List[str]:
    """Generate focused, non-generic Tavily queries dynamically from the extracted startup idea."""
    industry = _clean_text(idea.industry, max_words=6)
    problem = _clean_text(idea.problem, max_words=10)
    solution = _clean_text(idea.solution or idea.summary or idea.idea_text, max_words=10)
    audience = _clean_text(idea.target_audience, max_words=8)

    queries: List[str] = []

    # 1. Industry overview, market size & growth reports
    q1_parts = [industry or solution, "market size growth rate report trends"]
    queries.append(" ".join(p for p in q1_parts if p).strip())

    # 2. Customer demand & pain points
    q2_parts = [audience or industry, problem or solution, "customer demand pain points survey"]
    queries.append(" ".join(p for p in q2_parts if p).strip())

    # 3. Purchasing patterns & willingness to pay
    q3_parts = [industry or solution, audience, "pricing willingness to pay consumer behaviour"]
    queries.append(" ".join(p for p in q3_parts if p).strip())

    # 4. Adoption barriers, regulation & market entry trends
    q4_parts = [industry or solution, "adoption barriers regulations industry challenges"]
    queries.append(" ".join(p for p in q4_parts if p).strip())

    # Deduplicate while preserving order
    unique_queries: List[str] = []
    seen = set()
    for q in queries:
        normalized_q = re.sub(r"\s+", " ", q).strip()
        if normalized_q and normalized_q.lower() not in seen:
            seen.add(normalized_q.lower())
            unique_queries.append(normalized_q)

    return unique_queries


def gather_market_research(
    idea: ExtractedIdeaInput,
    existing_web_results: Optional[List[Dict[str, Any]]] = None,
    search_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
) -> Tuple[List[Dict[str, Any]], List[str], List[str], bool]:
    """
    Gather market research from Tavily across multiple targeted queries,
    reusing existing web search results without duplicating work.

    Returns:
        (deduplicated_sources, queries_used, limitations, is_partial)
    """
    queries = build_market_research_queries(idea)
    executor = search_fn or search_web_detailed

    collected: List[Dict[str, Any]] = []
    if existing_web_results:
        for item in existing_web_results:
            if isinstance(item, dict):
                norm = normalize_tavily_item(item, query=item.get("query") or "Initial idea web search")
                if norm:
                    collected.append(norm)

    limitations: List[str] = []
    queries_used: List[str] = []
    failed_queries = 0

    for query in queries:
        queries_used.append(query)
        try:
            results = executor(query, max_results=5, search_depth="advanced")
            for item in results or []:
                norm = normalize_tavily_item(item, query=query)
                if norm:
                    collected.append(norm)
        except TavilySearchError as exc:
            failed_queries += 1
            logger.warning("Tavily query failed (%s): %s", query, exc)
            limitations.append(f"Research query failed to retrieve external data: '{query}'.")
        except Exception as exc:
            failed_queries += 1
            logger.warning("Unexpected search error (%s): %s", type(exc).__name__, str(exc)[:160])
            limitations.append(f"Research query encountered an unexpected error: '{query}'.")

    deduped = deduplicate_sources(collected)

    if failed_queries == len(queries) and not deduped:
        raise MarketResearchUnavailableError(
            "Unable to retrieve market research because all Tavily web search requests failed."
        )

    is_partial = failed_queries > 0
    return deduped, queries_used, limitations, is_partial


def _extract_json_payload(raw_text: str) -> Dict[str, Any]:
    """Safely parse JSON from model output, handling markdown fences if present."""
    if not raw_text or not isinstance(raw_text, str):
        raise MarketAnalysisGenerationError("Groq returned an empty response.")

    text = raw_text.strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # Fallback: extract JSON inside ```json ... ``` or outermost braces
    fenced_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    candidate = fenced_match.group(1) if fenced_match else None
    if not candidate:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1 and end > start:
            candidate = text[start : end + 1]

    if candidate:
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise MarketAnalysisGenerationError("Groq returned malformed JSON.") from exc

    raise MarketAnalysisGenerationError("Groq response did not contain a valid JSON object.")


def _build_insufficient_evidence_result(
    idea: ExtractedIdeaInput,
    queries_used: List[str],
    limitations: List[str],
) -> MarketOpportunityResult:
    """Return an explicit insufficient-data result without fabricating any numbers or segments."""
    all_limitations = list(limitations)
    all_limitations.append(
        "Tavily web search returned no supporting external market research sources for this idea. "
        "No market size numbers, customer segments, or demand claims were fabricated."
    )
    return MarketOpportunityResult(
        status="insufficient_data",
        market_overview=MarketOverview(
            industry=idea.industry or "Not determined",
            market_category="Insufficient evidence",
            geographic_scope="Not determined",
            current_market_conditions="Insufficient external evidence retrieved to evaluate current market conditions.",
            relevant_trends_summary="Insufficient external evidence retrieved.",
            supporting_sources=[],
        ),
        market_demand=MarketDemand(
            evidence_of_demand=[],
            existing_customer_problems=[idea.problem] if idea.problem else [],
            demand_drivers=[],
            adoption_barriers=[],
            emerging_opportunities=[],
            demand_summary="Insufficient external evidence retrieved to verify market demand.",
        ),
        market_size=MarketSize(
            tam=None,
            sam=None,
            som=None,
            currency=None,
            methodology=None,
            evidence_status="insufficient_data",
            explanation="Insufficient reliable data: no external market reports or size figures were retrieved.",
        ),
        market_trends=[],
        customer_segments=[],
        recommended_target_segment=None,
        market_opportunities=[],
        market_barriers=[],
        recommendations=[],
        sources=[],
        limitations=all_limitations,
        research_queries_used=queries_used,
    )



from urllib.parse import urlsplit, urlunsplit


def _canonical_url(url: Optional[str]) -> str:
    """Normalize URLs for reliable source matching without removing meaningful paths."""
    if not url:
        return ""

    try:
        parsed = urlsplit(url.strip())

        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()

        # Treat HTTP and HTTPS as equivalent for source matching.
        if scheme in {"http", "https"}:
            scheme = "https"

        # Remove the common www prefix.
        if netloc.startswith("www."):
            netloc = netloc[4:]

        # Remove fragments, preserve query parameters and paths.
        path = parsed.path.rstrip("/")

        return urlunsplit((
            scheme,
            netloc,
            path,
            parsed.query,
            "",
        ))
    except (ValueError, AttributeError):
        return url.strip().rstrip("/")



def _sanitize_metric_estimate(
    metric: Optional[MarketMetricEstimate],
    valid_urls: set,
    metric_name: str,
    limitations: List[str],
) -> Optional[MarketMetricEstimate]:
    """Ensure TAM/SAM/SOM estimates are strictly grounded in retrieved Tavily URLs."""
    if metric is None:
        return None

    has_numeric = metric.value is not None or bool(metric.display_value)
    if not has_numeric:
        return None

    src_url = _canonical_url(metric.source_url)
    if not src_url or src_url not in valid_urls:
        limitations.append(
            f"{metric_name.upper()} numerical estimate was omitted because it lacked a verified retrieved source URL."
        )
        return None

    return metric


def _enforce_grounding(
    result: MarketOpportunityResult,
    sources: List[Dict[str, Any]],
    queries_used: List[str],
    research_limitations: List[str],
    is_partial: bool,
) -> MarketOpportunityResult:
    """Verify source citations against retrieved Tavily results and lock provenance."""
    valid_urls = {_canonical_url(s["url"]) for s in sources if s.get("url")}
    limitations = list(dict.fromkeys([*research_limitations, *result.limitations]))

    # Ground TAM / SAM / SOM
    tam = _sanitize_metric_estimate(result.market_size.tam, valid_urls, "tam", limitations)
    sam = _sanitize_metric_estimate(result.market_size.sam, valid_urls, "sam", limitations)
    som = _sanitize_metric_estimate(result.market_size.som, valid_urls, "som", limitations)

    if tam is None and sam is None and som is None:
        result.market_size = MarketSize(
            tam=None,
            sam=None,
            som=None,
            currency=None,
            methodology=result.market_size.methodology if result.market_size.evidence_status != "insufficient_data" else None,
            evidence_status="insufficient_data",
            explanation=(
                result.market_size.explanation
                or "Insufficient reliable data in retrieved sources to quantify TAM, SAM, or SOM."
            ),
        )
    else:
        supported_count = sum(1 for m in (tam, sam, som) if m is not None)
        result.market_size.tam = tam
        result.market_size.sam = sam
        result.market_size.som = som
        result.market_size.evidence_status = "supported" if supported_count == 3 else "partial"

    # Filter cited URLs in nested items to retrieved URLs only
    result.market_overview.supporting_sources = [
        u for u in result.market_overview.supporting_sources if _canonical_url(u) in valid_urls
    ]

    for ev in result.market_demand.evidence_of_demand:
        if ev.source_url and _canonical_url(ev.source_url) not in valid_urls:
            ev.source_url = None

    for trend in result.market_trends:
        trend.supporting_sources = [
            u for u in trend.supporting_sources if _canonical_url(u) in valid_urls
        ]

    for seg in result.customer_segments:
        seg.evidence_sources = [
            ref for ref in seg.evidence_sources if _canonical_url(ref.url) in valid_urls
        ]
        if seg.willingness_to_pay.source_url and _canonical_url(seg.willingness_to_pay.source_url) not in valid_urls:
            seg.willingness_to_pay.source_url = None
            if seg.willingness_to_pay.evidence_status == "supported":
                seg.willingness_to_pay.evidence_status = "insufficient_data"

    if result.recommended_target_segment:
        result.recommended_target_segment.evidence_sources = [
            ref
            for ref in result.recommended_target_segment.evidence_sources
            if _canonical_url(ref.url) in valid_urls
        ]

    for factor in result.market_opportunities:
        factor.supporting_sources = [
            u for u in factor.supporting_sources if _canonical_url(u) in valid_urls
        ]
    for factor in result.market_barriers:
        factor.supporting_sources = [
            u for u in factor.supporting_sources if _canonical_url(u) in valid_urls
        ]

    # Always attach the exact preserved Tavily sources
    result.sources = [ResearchSource(**s) for s in sources]
    result.research_queries_used = queries_used
    result.limitations = limitations
    if is_partial and result.status == "completed":
        result.status = "partial"

    return result


def _build_analysis_prompt(idea: ExtractedIdeaInput, sources: List[Dict[str, Any]]) -> str:
    compact_sources = [
        {
            "title": s["title"],
            "url": s["url"],
            "source": s.get("source"),
            "published_date": s.get("published_date"),
            "credibility_tier": s.get("credibility_tier"),
            "content": s["content"][:800],
        }
        for s in sources[:8]
    ]

    schema_guide = {
        "status": "completed | partial | insufficient_data",
        "market_overview": {
            "industry": "string",
            "market_category": "string",
            "geographic_scope": "string",
            "current_market_conditions": "string",
            "relevant_trends_summary": "string",
            "supporting_sources": ["exact URL from sources"],
        },
        "market_demand": {
            "evidence_of_demand": [
                {"claim": "string", "source_title": "string", "source_url": "exact URL from sources"}
            ],
            "existing_customer_problems": ["string"],
            "demand_drivers": ["string"],
            "adoption_barriers": ["string"],
            "emerging_opportunities": ["string"],
            "demand_summary": "string",
        },
        "market_size": {
            "tam": {
                "value": 0.0,
                "display_value": "e.g. $12.5B",
                "unit": "USD billions",
                "currency": "USD",
                "year": "2025",
                "geographic_scope": "Global",
                "source_title": "exact title",
                "source_url": "exact URL from sources",
                "source_date": "date or null",
                "assumptions": "exact basis/assumptions from source",
                "evidence_status": "supported",
            },
            "sam": None,
            "som": None,
            "currency": "USD or null",
            "methodology": "string or null",
            "evidence_status": "supported | partial | insufficient_data",
            "explanation": "string",
        },
        "market_trends": [
            {
                "title": "string",
                "category": "industry_trend | growth_indicator | technology_change | consumer_behaviour | new_entrant_opportunity",
                "description": "string",
                "impact": "positive | negative | mixed | neutral",
                "supporting_sources": ["exact URL from sources"],
            }
        ],
        "customer_segments": [
            {
                "segment_name": "string",
                "business_model_type": "B2B | B2C | B2B2C | Mixed",
                "segment_description": "string",
                "customer_profile": {
                    "demographics": "string or null",
                    "geography": "string or null",
                    "psychographics": "string or null",
                    "behaviours": "string or null",
                    "industry_and_org_size": "string or null (required for B2B)",
                },
                "needs": ["string"],
                "pain_points": ["string"],
                "existing_alternatives": ["string"],
                "buying_motivations": ["string"],
                "willingness_to_pay": {
                    "assessment": "string",
                    "evidence_status": "supported | partial | insufficient_data",
                    "source_url": "exact URL or null",
                },
                "estimated_attractiveness": "High | Medium | Low",
                "attractiveness_explanation": "string",
                "evidence_sources": [{"title": "string", "url": "exact URL from sources"}],
            }
        ],
        "recommended_target_segment": {
            "segment_name": "must match one of customer_segments",
            "rationale": "string",
            "key_advantages": ["string"],
            "initial_go_to_market_focus": "string",
            "evidence_sources": [{"title": "string", "url": "exact URL from sources"}],
        },
        "market_opportunities": [
            {
                "title": "string",
                "description": "string",
                "category": "string",
                "level": "High | Medium | Low",
                "regulatory_concern": False,
                "supporting_sources": ["exact URL from sources"],
            }
        ],
        "market_barriers": [
            {
                "title": "string",
                "description": "string",
                "category": "string",
                "level": "High | Medium | Low",
                "regulatory_concern": True,
                "supporting_sources": ["exact URL from sources"],
            }
        ],
        "market_entry_assessment": {
            "regulatory_concerns": ["string"],
            "market_uncertainties": ["string"],
            "recommended_entry_approach": "string",
        },
        "recommendations": [
            {
                "title": "string",
                "action": "string",
                "rationale": "string",
                "priority": "High | Medium | Low",
            }
        ],
        "limitations": ["string"],
    }

    return f"""
You are a senior startup market analyst and customer segmentation strategist.

Analyse the startup idea below using ONLY the supplied Tavily external research sources.

STARTUP IDEA DETAILS:
{json.dumps(idea.model_dump(), indent=2)}

RETRIEVED EXTERNAL SOURCES (prefer government, research org, academic, and reputable publications):
{json.dumps(compact_sources, indent=2)}

CRITICAL GROUNDING & ANTI-HALLUCINATION RULES:
1. Do NOT invent statistics, market sizes, CAGR percentages, pricing numbers, URLs, or source names.
2. Every factual claim, trend, demand signal, and market size estimate MUST cite exact URLs present in RETRIEVED EXTERNAL SOURCES.
 3. For market_size (TAM, SAM, SOM):

   A. TAM (Total Addressable Market):
   - Define TAM specifically for the product category and problem solved by this startup.
   - Do NOT use the entire parent industry market unless the startup genuinely addresses that entire market.
   - Prefer the most relevant product-category market figure from retrieved sources.
   - Clearly state the geography, year, currency, and source.

   B. SAM (Serviceable Available Market):
   - Estimate only the portion of TAM that matches the startup's actual target customers, product scope, and intended geography.
   - Use retrieved figures and transparent calculations only.
   - Explain the filtering assumptions, such as target geography, customer type, or applicable use case.
   - Do not invent market shares or customer counts.

   C. SOM (Serviceable Obtainable Market):
   - Estimate only the realistically obtainable portion of SAM.
   - Use retrieved evidence about adoption, competition, customer acquisition, pricing, or market penetration.
   - If a reliable calculation cannot be made from retrieved evidence, return null.
   - Never assume an arbitrary percentage of SAM.

   D. Evidence and calculations:
   - ONLY populate numerical value and display_value when retrieved sources explicitly support a market size number or a transparent calculation grounded directly in retrieved figures.
   - Each numerical estimate must include source_title, source_url, source_date, currency, geographic_scope, and assumptions.
   - source_url MUST exactly match a URL in RETRIEVED EXTERNAL SOURCES.
   - Do NOT treat a vague search snippet as a verified statistic.
   - Distinguish directly reported figures from calculated estimates.
   - For calculated estimates, show the calculation and identify the retrieved figures used.
   - Do not use the same broad industry statistic as TAM, SAM, and SOM.
   - If evidence supports only TAM, populate TAM and leave SAM and SOM null.
   - If reliable evidence is unavailable for TAM, SAM, or SOM, set that field to null.
   - If none can be reliably quantified, set tam, sam, som, currency, and methodology to null, set evidence_status to insufficient_data, and explain why in explanation.
   - Set evidence_status to supported, partial, or insufficient_data accurately.
   - Never fabricate a numerical estimate.
4. For customer_segments:
   - Identify 3 to 4 distinct, realistic customer segments specifically tailored to this startup idea (never generic filler).
   - Determine whether the idea is B2B, B2C, B2B2C, or Mixed, and populate `industry_and_org_size` for B2B segments and demographic/psychographic/behavioural details appropriately.
   - Only report `willingness_to_pay` as `"supported"` when pricing or willingness-to-pay evidence appears in the retrieved sources; otherwise set `evidence_status: "insufficient_data"` and explain what needs validation.
   - Clearly select the single best `recommended_target_segment` to target first and explain why.
5. Explicitly document any gaps, conflicting reports, or missing evidence in `limitations`.

Return a single valid JSON object matching this exact schema structure:
{json.dumps(schema_guide, indent=2)}
""".strip()


def analyze_market_opportunity(
    extracted_details: Any,
    existing_web_results: Optional[List[Dict[str, Any]]] = None,
    search_fn: Optional[Callable[..., List[Dict[str, Any]]]] = None,
    llm_client: Optional[Any] = None,
) -> MarketOpportunityResult:
    """
    Execute the Market Opportunity and Customer Segmentation Agent.

    Args:
        extracted_details: Output from Idea Extraction Agent (dict or ExtractedIdeaInput).
        existing_web_results: Optional Tavily results already retrieved earlier in the pipeline.
        search_fn: Optional callable override for Tavily search (used in tests).
        llm_client: Optional Groq-compatible client override (used in tests).

    Returns:
        Validated MarketOpportunityResult Pydantic model.
    """
    idea = normalize_extracted_idea(extracted_details)

    sources, queries_used, research_limitations, is_partial = gather_market_research(
        idea=idea,
        existing_web_results=existing_web_results,
        search_fn=search_fn,
    )

    if not sources:
        return _build_insufficient_evidence_result(
            idea=idea,
            queries_used=queries_used,
            limitations=research_limitations,
        )

    client = _get_groq_client(llm_client)
    prompt = _build_analysis_prompt(idea, sources)

    try:
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are an evidence-first market research analyst. "
                        "Respond strictly with valid JSON matching the requested schema. "
                        "Never fabricate numbers, market sizes, or source URLs."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
        )
        raw_content = response.choices[0].message.content
    except MarketAnalysisGenerationError:
        raise
    except Exception as exc:
        logger.exception("Groq market opportunity request failed")
        raise MarketAnalysisGenerationError(
            f"AI market opportunity synthesis failed: {str(exc)}"
        ) from exc

    parsed = _extract_json_payload(raw_content)

    required_keys = ("market_overview", "market_demand", "market_size", "customer_segments")
    missing_keys = [k for k in required_keys if k not in parsed]
    if missing_keys:
        logger.warning("Groq market opportunity output missing required keys: %s", missing_keys)
        raise MarketAnalysisGenerationError(
            f"AI market opportunity output is missing required sections: {', '.join(missing_keys)}."
        )

    try:
        # Ensure defaults exist before strict Pydantic validation
        parsed.setdefault("research_queries_used", queries_used)
        parsed.setdefault("sources", [])
        result = MarketOpportunityResult.model_validate(parsed)
    except ValidationError as exc:
        logger.warning("Market opportunity schema validation failed: %s", exc.error_count())
        raise MarketAnalysisGenerationError(
            "AI returned market opportunity data that failed schema validation."
        ) from exc

    return _enforce_grounding(
        result=result,
        sources=sources,
        queries_used=queries_used,
        research_limitations=research_limitations,
        is_partial=is_partial,
    )




def test_market_size_validates_tam_sam_som_independently():
    payload = _valid_b2c_payload()

    payload["market_size"]["sam"] = {
        "value": 45.0,
        "display_value": "$45B",
        "unit": "USD billions",
        "currency": "USD",
        "year": "2025",
        "geographic_scope": "North America",
        "source_title": "U.S. Department of Education Digital Learning Survey",
        "source_url": "https://www.ed.gov/digital-learning-survey",
        "source_date": "2025-01-15",
        "assumptions": "Segment estimate supported by the cited source.",
        "evidence_status": "supported",
    }

    payload["market_size"]["som"] = {
        "value": 2.0,
        "display_value": "$2B",
        "unit": "USD billions",
        "currency": "USD",
        "year": "2025",
        "geographic_scope": "North America",
        "source_title": "Unverified SOM Report",
        "source_url": "https://fake.example.com/som",
        "source_date": "2025-01-01",
        "assumptions": "Unverified estimate.",
        "evidence_status": "supported",
    }

    result = analyze_market_opportunity(
        extracted_details={
            "industry": "Education & Learning",
            "problem": "Students struggle with unstructured study.",
            "solution": "AI study planner.",
            "target_audience": "College students",
        },
        search_fn=lambda q, **kw: _sample_sources(),
        llm_client=_make_fake_groq_client(payload),
    )

    assert result.market_size.tam is not None
    assert result.market_size.sam is not None
    assert result.market_size.som is None
    assert result.market_size.evidence_status == "partial"
    assert any("SOM" in item for item in result.limitations)
