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
import time
from concurrent.futures import ThreadPoolExecutor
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
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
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


_BOILERPLATE_PREFIX_RE = re.compile(
    r"^(an?\s+|the\s+)?(ai[- ]powered|smart|digital|online|mobile|web|cloud[- ]based|automated|personalized|personalised)?\s*"
    r"(platform|app|application|tool|system|software|solution|service|marketplace)\s+"
    r"(that\s+helps?|to\s+help|for|which)\s+",
    re.IGNORECASE,
)

_GEO_PATTERNS = [
    (r"\bindia\b", "India"),
    (r"\bunited states\b|\bu\.?s\.?a?\.?\b|\bus market\b", "United States"),
    (r"\bunited kingdom\b|\bu\.?k\.?\b", "United Kingdom"),
    (r"\beurope(?:an)?\b|\beu\b", "Europe"),
    (r"\bnorth america\b", "North America"),
    (r"\basia[- ]pacific\b|\bapac\b", "Asia Pacific"),
    (r"\bcanada\b", "Canada"),
    (r"\baustralia\b", "Australia"),
]


def _extract_product_category(idea: ExtractedIdeaInput) -> str:
    """Derive a concise product-category phrase rather than relying only on broad industry."""
    raw = (idea.solution or idea.summary or idea.problem or idea.idea_text or "").strip()
    if not raw:
        return _clean_text(idea.industry, max_words=6)
    cleaned = re.sub(r"\s+", " ", raw).strip()
    stripped = _BOILERPLATE_PREFIX_RE.sub("", cleaned).strip()
    phrase = _clean_text(stripped or cleaned, max_words=9)
    return phrase


def _extract_geography_hint(idea: ExtractedIdeaInput) -> str:
    combined = " ".join(
        part for part in (idea.target_audience, idea.summary, idea.problem, idea.solution, idea.idea_text) if part
    )
    for pattern, label in _GEO_PATTERNS:
        if re.search(pattern, combined, flags=re.IGNORECASE):
            return label
    return ""


def build_market_research_queries(idea: ExtractedIdeaInput) -> List[str]:
    """Generate focused, non-generic Tavily queries dynamically from the extracted startup idea."""
    industry = _clean_text(idea.industry, max_words=6)
    category = _extract_product_category(idea)
    problem = _clean_text(idea.problem, max_words=9)
    audience = _clean_text(idea.target_audience, max_words=7)
    geo_hint = _extract_geography_hint(idea)

    queries: List[str] = []

    # 1. Product-category market size, CAGR, revenue & geography
    q1_parts = [category or industry, "market size revenue CAGR report", geo_hint]
    queries.append(" ".join(p for p in q1_parts if p).strip())

    # 2. Target customer population, adoption & customer demand
    q2_parts = [audience or category, problem or category, "population statistics adoption customer demand survey", geo_hint]
    queries.append(" ".join(p for p in q2_parts if p).strip())

    # 3. Spending, pricing, willingness to pay & competitor share
    q3_parts = [category or industry, audience, "pricing average spend willingness to pay market share", geo_hint]
    queries.append(" ".join(p for p in q3_parts if p).strip())

    # 4. Adoption barriers, regulation & industry trends
    q4_parts = [category or industry, industry if industry and industry.lower() not in (category or "").lower() else "", "adoption barriers regulations industry trends"]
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

    def _run_single_query(query_text: str):
        limit = 6 if query_text == queries[0] else 5
        return executor(query_text, max_results=limit, search_depth="advanced")

    query_results: List[Tuple[str, Optional[List[Dict[str, Any]]], Optional[Exception]]] = []
    if len(queries) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(queries))) as pool:
            futures = [(q, pool.submit(_run_single_query, q)) for q in queries]
            for q, fut in futures:
                try:
                    query_results.append((q, fut.result(), None))
                except Exception as exc:
                    query_results.append((q, None, exc))
    else:
        for q in queries:
            try:
                query_results.append((q, _run_single_query(q), None))
            except Exception as exc:
                query_results.append((q, None, exc))

    for query, results, err in query_results:
        queries_used.append(query)
        if err is not None:
            failed_queries += 1
            if isinstance(err, TavilySearchError):
                logger.warning("Tavily query failed (%s): %s", query, err)
                limitations.append(f"Research query failed to retrieve external data: '{query}'.")
            else:
                logger.warning("Unexpected search error (%s): %s", type(err).__name__, str(err)[:160])
                limitations.append(f"Research query encountered an unexpected error: '{query}'.")
            continue

        for item in results or []:
            norm = normalize_tavily_item(item, query=query)
            if norm:
                collected.append(norm)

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


def _comparable_metric_amount(metric: Optional[MarketMetricEstimate]) -> Optional[float]:
    """Normalize a metric value to base currency units for relative TAM >= SAM >= SOM checks."""
    if metric is None or metric.value is None:
        return None
    try:
        val = float(metric.value)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None

    unit = (metric.unit or "").lower()
    if "trillion" in unit:
        return val * 1_000_000_000_000
    if "billion" in unit:
        return val * 1_000_000_000
    if "million" in unit:
        return val * 1_000_000
    if "thousand" in unit:
        return val * 1_000
    return val


def _sanitize_metric_estimate(
    metric: Optional[MarketMetricEstimate],
    valid_urls: set,
    metric_name: str,
    limitations: List[str],
) -> Optional[MarketMetricEstimate]:
    """Ensure TAM/SAM/SOM source citations are strictly grounded, while allowing clearly labeled modeled estimates."""
    if metric is None:
        return None

    has_numeric = metric.value is not None or bool(metric.display_value)
    if not has_numeric:
        return None

    # Validate input_sources against retrieved URLs
    verified_inputs = [
        ref for ref in (metric.input_sources or [])
        if ref.url and _canonical_url(ref.url) in valid_urls
    ]
    metric.input_sources = verified_inputs

    # Handle single URL or fallback to verified input source
    raw_url = (metric.source_url or "").split(",")[0].strip() if metric.source_url else ""
    src_url = _canonical_url(raw_url)
    if (not src_url or src_url not in valid_urls) and verified_inputs:
        metric.source_url = verified_inputs[0].url
        if not metric.source_title and verified_inputs[0].title:
            metric.source_title = verified_inputs[0].title
        src_url = _canonical_url(metric.source_url)

    is_explicit_estimate = (
        metric.evidence_status == "estimated" or metric.estimation_type == "estimated"
    )

    if raw_url and (not src_url or src_url not in valid_urls):
        # Never allow a fabricated or unretrieved URL to remain attached
        limitations.append(
            f"{metric_name.upper()} numerical estimate was omitted because it lacked a verified retrieved source URL."
        )
        return None

    if not src_url or src_url not in valid_urls:
        if is_explicit_estimate:
            metric.source_url = None
            metric.source_title = None
            metric.evidence_status = "estimated"
            metric.estimation_type = "estimated"
            if not metric.assumptions:
                metric.assumptions = "Modeled estimate derived from idea scope and market context; requires primary validation."
            limitations.append(
                f"{metric_name.upper()} is a modeled estimate because no direct numerical source was found in retrieved research."
            )
            return metric

        limitations.append(
            f"{metric_name.upper()} numerical estimate was omitted because it lacked a verified retrieved source URL."
        )
        return None

    if metric.estimation_type is None:
        metric.estimation_type = "calculated" if metric.formula else "directly_reported"

    return metric


def _is_duplicate_metric(
    candidate: Optional[MarketMetricEstimate],
    reference: Optional[MarketMetricEstimate],
) -> bool:
    """Detect when SAM or SOM merely repeats the exact same figure as a broader tier."""
    if candidate is None or reference is None:
        return False
    if candidate.formula:
        return False
    cand_amt = _comparable_metric_amount(candidate)
    ref_amt = _comparable_metric_amount(reference)
    if cand_amt is not None and ref_amt is not None and abs(cand_amt - ref_amt) < 1e-6:
        cand_geo = (candidate.geographic_scope or "").strip().lower()
        ref_geo = (reference.geographic_scope or "").strip().lower()
        cand_curr = (candidate.currency or "").strip().upper()
        ref_curr = (reference.currency or "").strip().upper()
        if cand_curr == ref_curr and cand_geo == ref_geo:
            return True
    return False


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

    # Prevent copying broad TAM directly into SAM/SOM without distinct scope or formula
    if _is_duplicate_metric(sam, tam):
        limitations.append(
            "SAM was omitted because it duplicated the broad TAM figure without distinct segment filtering or calculation."
        )
        sam = None

    if _is_duplicate_metric(som, sam or tam):
        limitations.append(
            "SOM was omitted because it duplicated a broader market tier without a distinct obtainable-market calculation."
        )
        som = None

    # Enforce logical TAM >= SAM >= SOM when currencies and units match
    tam_amt = _comparable_metric_amount(tam)
    sam_amt = _comparable_metric_amount(sam)
    som_amt = _comparable_metric_amount(som)
    tam_curr = (tam.currency or result.market_size.currency or "").upper() if tam else ""
    sam_curr = (sam.currency or result.market_size.currency or "").upper() if sam else ""
    som_curr = (som.currency or result.market_size.currency or "").upper() if som else ""

    if tam_amt and sam_amt and tam_curr == sam_curr and sam_amt > tam_amt:
        limitations.append("SAM was omitted because the calculated value exceeded TAM.")
        sam = None
        sam_amt = None

    upper_tier_amt = sam_amt or tam_amt
    upper_tier_curr = sam_curr if sam_amt else tam_curr
    if upper_tier_amt and som_amt and upper_tier_curr == som_curr and som_amt > upper_tier_amt:
        limitations.append("SOM was omitted because the estimated value exceeded the serviceable/addressable market.")
        som = None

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
            missing_evidence=result.market_size.missing_evidence,
        )
    else:
        supported_count = sum(1 for m in (tam, sam, som) if m is not None)
        real_backed_count = sum(
            1 for m in (tam, sam, som)
            if m is not None and m.evidence_status in ("supported", "partial")
        )
        result.market_size.tam = tam
        result.market_size.sam = sam
        result.market_size.som = som
        if supported_count == 3 and real_backed_count == 3:
            result.market_size.evidence_status = "supported"
        elif real_backed_count >= 1:
            result.market_size.evidence_status = "partial"
        else:
            result.market_size.evidence_status = "estimated"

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
    for rec in result.recommendations:
        rec.supporting_sources = [
            u for u in rec.supporting_sources if _canonical_url(u) in valid_urls
        ]

    # Always attach the exact preserved Tavily sources
    result.sources = [ResearchSource(**s) for s in sources]
    result.research_queries_used = queries_used
    result.limitations = limitations
    if is_partial and result.status == "completed":
        result.status = "partial"

    return result


_QUANT_SIGNAL_RE = re.compile(
    r"(\$|₹|€|£|\bUSD\b|\bINR\b|\bEUR\b|\bGBP\b|\bbillion\b|\bmillion\b|\btrillion\b|\bCAGR\b|\bmarket size\b|\bpopulation\b|\badoption\b|\bspending\b|\bpricing\b|\brevenue\b|\d+%)",
    re.IGNORECASE,
)


def _select_prompt_sources(sources: List[Dict[str, Any]], max_sources: int = 12) -> List[Dict[str, Any]]:
    """Select up to max_sources balancing source credibility and quantitative market-sizing signals."""
    if len(sources) <= max_sources:
        return sources

    tier_bonus = {
        "government_official": 4,
        "research_org": 4,
        "academic": 3,
        "industry_association": 2,
        "business_publication": 2,
        "web_source": 0,
    }

    scored = []
    for idx, src in enumerate(sources):
        text = f"{src.get('title', '')} {src.get('content', '')}"
        quant_hits = len(_QUANT_SIGNAL_RE.findall(text))
        score = tier_bonus.get(src.get("credibility_tier") or "web_source", 0) + min(quant_hits, 8)
        scored.append((score, -idx, src))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:max_sources]]


_TREND_SIGNAL_RE = re.compile(
    r"(\btrend\b|\bgrowth\b|\bCAGR\b|\badoption\b|\bbarrier\b|\bchallenge\b|\bregulat|\bprivacy\b|\bcompliance\b|\bopportunit|\bshift\b|\bdemand\b|\b2024\b|\b2025\b|\b2026\b)",
    re.IGNORECASE,
)


def _select_trend_sources(sources: List[Dict[str, Any]], max_sources: int = 7) -> List[Dict[str, Any]]:
    """Select sources rich in trends, barriers, regulations, and demand signals."""
    if len(sources) <= max_sources:
        return sources

    tier_bonus = {
        "government_official": 3,
        "research_org": 3,
        "academic": 2,
        "industry_association": 2,
        "business_publication": 2,
        "web_source": 0,
    }
    scored = []
    for idx, src in enumerate(sources):
        text = f"{src.get('title', '')} {src.get('content', '')}"
        hits = len(_TREND_SIGNAL_RE.findall(text))
        score = tier_bonus.get(src.get("credibility_tier") or "web_source", 0) + min(hits, 8)
        scored.append((score, -idx, src))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in scored[:max_sources]]


def _build_analysis_prompt(idea: ExtractedIdeaInput, sources: List[Dict[str, Any]]) -> str:
    selected_sources = _select_prompt_sources(sources, max_sources=7)
    compact_sources = [
        {
            "title": s["title"],
            "url": s["url"],
            "source": s.get("source"),
            "published_date": s.get("published_date"),
            "credibility_tier": s.get("credibility_tier"),
            "content": s["content"][:550],
        }
        for s in selected_sources
    ]

    schema_guide = {
        "status": "completed|partial|insufficient_data",
        "market_overview": {
            "industry": "str",
            "market_category": "str",
            "market_definition": "str",
            "geographic_scope": "str",
            "target_market_description": "str",
            "current_market_conditions": "str",
            "relevant_trends_summary": "str",
            "supporting_sources": ["exact URL"],
        },
        "market_demand": {
            "evidence_of_demand": [{"claim": "str", "source_title": "str", "source_url": "exact URL"}],
            "existing_customer_problems": ["str"],
            "demand_drivers": ["str"],
            "customer_behaviour_insights": ["str"],
            "adoption_barriers": ["str"],
            "emerging_opportunities": ["str"],
            "demand_summary": "str",
            "demand_limitations": "str",
        },
        "market_size": {
            "tam": {
                "value": 0.0,
                "display_value": "str",
                "unit": "str",
                "currency": "USD|INR|etc",
                "year": "str",
                "geographic_scope": "str",
                "estimation_type": "directly_reported|calculated|estimated",
                "estimation_period": "str",
                "formula": "str|null",
                "source_title": "str|null",
                "source_url": "exact URL|null",
                "source_date": "str|null",
                "assumptions": "str",
                "context_note": "1-2 sentences explaining figure and context",
                "input_sources": [{"title": "str", "url": "exact URL"}],
                "evidence_status": "supported|partial|estimated",
            },
            "sam": "same object as tam (never null)",
            "som": "same object as tam (never null)",
            "currency": "str",
            "methodology": "str",
            "evidence_status": "supported|partial|estimated",
            "explanation": "str",
            "missing_evidence": ["str"],
        },
        "customer_segments": [
            {
                "segment_name": "str",
                "business_model_type": "B2B|B2C|B2B2C|Mixed",
                "segment_description": "str",
                "customer_profile": {
                    "demographics": "str|null",
                    "geography": "str|null",
                    "psychographics": "str|null",
                    "behaviours": "str|null",
                    "industry_and_org_size": "str|null",
                },
                "needs": ["str"],
                "pain_points": ["str"],
                "existing_alternatives": ["str"],
                "buying_motivations": ["str"],
                "willingness_to_pay": {"assessment": "str", "evidence_status": "supported|partial|insufficient_data", "source_url": "exact URL|null"},
                "estimated_attractiveness": "High|Medium|Low",
                "attractiveness_explanation": "str",
                "accessibility": "High|Medium|Low",
                "competition_level": "High|Medium|Low",
                "recommended_priority": "Primary|Secondary|Explore Later",
                "evidence_status": "supported|partial|insufficient_data",
                "validation_required": True,
                "evidence_sources": [{"title": "str", "url": "exact URL"}],
            }
        ],
        "recommended_target_segment": {
            "segment_name": "must match a customer_segment",
            "rationale": "str",
            "key_advantages": ["str"],
            "initial_go_to_market_focus": "str",
            "evidence_sources": [{"title": "str", "url": "exact URL"}],
        },
        "limitations": ["str"],
    }

    return f"""
Analyse the startup idea using the supplied external sources. Never invent URLs or pretend assumptions are verified facts; cite only exact URLs from SOURCES.

IDEA:
{json.dumps(idea.model_dump(), separators=(",", ":"))}

SOURCES:
{json.dumps(compact_sources, separators=(",", ":"))}

RULES:
1. ALWAYS populate ALL THREE of tam, sam, and som in market_size (matching currency, TAM >= SAM >= SOM):
   - Cite real figures from SOURCES first (set estimation_type="directly_reported" or "calculated", evidence_status="supported" or "partial", exact source_url).
   - Where real numbers for TAM, SAM, or SOM are missing in SOURCES, compute a realistic bottom-up/filtered modeled estimate (set estimation_type="estimated", evidence_status="estimated", source_url=null, real related URLs in input_sources if helpful, exact formula, clear assumptions, and helpful context_note).
   - Never repeat identical figures across TAM, SAM, and SOM.
2. ALWAYS include customer_segments (3 distinct, idea-specific segments) AND 1 recommended_target_segment matching one of those segments.
3. Document modeled assumptions and gaps in limitations and missing_evidence.

Return valid JSON matching this schema:
{json.dumps(schema_guide, separators=(",", ":"))}
""".strip()


def _build_trends_and_strategy_prompt(
    idea: ExtractedIdeaInput,
    sources: List[Dict[str, Any]],
    segment_names: List[str],
    need_recommended_segment: bool,
) -> str:
    selected_sources = _select_trend_sources(sources, max_sources=7)
    compact_sources = [
        {
            "title": s["title"],
            "url": s["url"],
            "source": s.get("source"),
            "published_date": s.get("published_date"),
            "content": s["content"][:550],
        }
        for s in selected_sources
    ]

    schema_guide: Dict[str, Any] = {
        "market_trends": [
            {
                "title": "str",
                "category": "industry_trend|growth_indicator|technology_change|consumer_behaviour|new_entrant_opportunity",
                "description": "str",
                "why_it_matters": "why this trend matters to this specific startup",
                "supporting_evidence": "specific evidence from SOURCES",
                "year": "2025 or null",
                "impact": "positive|negative|mixed|neutral",
                "supporting_sources": ["exact URL"],
            }
        ],
        "market_opportunities": [
            {
                "title": "str",
                "description": "str",
                "relevance_to_startup": "str",
                "evidence": "str",
                "validation_status": "Source-backed|Hypothesis requiring validation",
                "category": "str",
                "level": "High|Medium|Low",
                "regulatory_concern": False,
                "supporting_sources": ["exact URL"],
            }
        ],
        "market_barriers": [
            {
                "title": "str",
                "description": "str",
                "relevance_to_startup": "str",
                "evidence": "str",
                "validation_status": "Source-backed|Hypothesis requiring validation",
                "category": "Competition|Regulation|Capital|Technology|Customer Acquisition|Operations",
                "level": "High|Medium|Low",
                "regulatory_concern": False,
                "supporting_sources": ["exact URL"],
            }
        ],
        "market_entry_assessment": {
            "regulatory_concerns": ["str"],
            "market_uncertainties": ["str"],
            "recommended_entry_approach": "str",
        },
        "recommendations": [
            {
                "title": "str",
                "category": "Market Validation|Customer Research|Product Positioning|Pricing Validation|Distribution|Competitive Differentiation",
                "action": "concrete next step for this startup",
                "rationale": "reason tied to research findings or gaps",
                "expected_benefit": "str",
                "supporting_evidence": "str",
                "supporting_sources": ["exact URL"],
                "priority": "High|Medium|Low",
            }
        ],
        "limitations": ["str"],
    }

    if need_recommended_segment and segment_names:
        schema_guide["recommended_target_segment"] = {
            "segment_name": f"must exactly match one of {segment_names}",
            "rationale": "str",
            "key_advantages": ["str"],
            "initial_go_to_market_focus": "str",
            "evidence_sources": [{"title": "str", "url": "exact URL"}],
        }

    return f"""
Generate evidence-grounded market trends, entry opportunities, entry barriers, entry assessment, and actionable startup recommendations using ONLY the supplied sources and startup context. Never invent URLs.

IDEA:
{json.dumps(idea.model_dump(), separators=(",", ":"))}

IDENTIFIED_SEGMENTS:
{json.dumps(segment_names, separators=(",", ":"))}

SOURCES:
{json.dumps(compact_sources, separators=(",", ":"))}

RULES:
1. market_trends: Return 3-4 trends grounded in SOURCES directly relevant to this startup's product category, technology adoption, or customer behaviour. Cite exact source URLs in supporting_sources.
2. market_opportunities: Return 3-4 realistic opportunities (unmet needs, underserved segments, emerging demand, differentiation) grounded in SOURCES + idea context. Label unverified items validation_status="Hypothesis requiring validation".
3. market_barriers: Return 3-4 realistic entry barriers (competition, regulation, capital, customer acquisition, tech/ops challenges) grounded in SOURCES + idea context.
4. market_entry_assessment: Populate regulatory_concerns, market_uncertainties, and a concrete recommended_entry_approach.
5. recommendations: Return 3-4 specific, actionable next steps tailored to THIS startup (never generic filler), citing supporting_sources where available and explaining what research/validation to perform.
6. Every URL in supporting_sources or evidence_sources MUST exactly match a URL in SOURCES.

Return valid JSON matching this schema:
{json.dumps(schema_guide, separators=(",", ":"))}
""".strip()


def _normalize_enum(value: Any, allowed: Tuple[str, ...], default: str) -> str:
    if isinstance(value, str):
        stripped = value.strip()
        for option in allowed:
            if stripped.lower() == option.lower():
                return option
    return default


def _normalize_source_refs(items: Any) -> List[Dict[str, Any]]:
    if not isinstance(items, list):
        return []
    cleaned = []
    for item in items:
        if isinstance(item, dict) and isinstance(item.get("url"), str) and item["url"].strip():
            cleaned.append({
                "title": str(item["title"]).strip() if item.get("title") else None,
                "url": item["url"].strip(),
            })
        elif isinstance(item, str) and item.strip().startswith(("http://", "https://")):
            cleaned.append({"title": None, "url": item.strip()})
    return cleaned


def _parse_numeric_value(raw: Any) -> Optional[float]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        cleaned = raw.replace(",", "").strip()
        match = re.search(r"-?\d+(?:\.\d+)?", cleaned)
        if match:
            try:
                return float(match.group(0))
            except ValueError:
                return None
    return None


def _normalize_metric_dict(metric: Any) -> Any:
    if not isinstance(metric, dict):
        return None
    m = dict(metric)
    raw_val = m.get("value")
    parsed_val = _parse_numeric_value(raw_val)
    if isinstance(raw_val, str) and not m.get("display_value") and raw_val.strip():
        if re.search(r"\d", raw_val):
            m["display_value"] = raw_val.strip()
    m["value"] = parsed_val

    for str_field in ("year", "source_date", "estimation_period", "currency", "unit", "geographic_scope", "formula"):
        if m.get(str_field) is not None and not isinstance(m[str_field], str):
            m[str_field] = str(m[str_field])

    m["evidence_status"] = _normalize_enum(
        m.get("evidence_status"),
        ("supported", "partial", "estimated", "insufficient_data"),
        "partial" if (parsed_val is not None or m.get("display_value")) else "insufficient_data",
    )

    est_type = m.get("estimation_type")
    if isinstance(est_type, str):
        lowered = est_type.strip().lower()
        if lowered in ("directly_reported", "reported", "direct"):
            m["estimation_type"] = "directly_reported"
        elif lowered in ("calculated", "derived", "bottom_up", "top_down"):
            m["estimation_type"] = "calculated"
        elif lowered in ("estimated", "modeled", "modelled", "projected"):
            m["estimation_type"] = "estimated"
        else:
            m["estimation_type"] = None
    else:
        m["estimation_type"] = None

    m["input_sources"] = _normalize_source_refs(m.get("input_sources"))
    return m


def _normalize_llm_payload(parsed: Dict[str, Any]) -> Dict[str, Any]:
    """Coerce common LLM JSON formatting quirks before strict Pydantic validation."""
    data = dict(parsed)

    data["status"] = _normalize_enum(
        data.get("status"), ("completed", "partial", "insufficient_data"), "completed"
    )

    # Market size normalization (preserve non-dict error for malformed tests)
    if isinstance(data.get("market_size"), dict):
        ms = dict(data["market_size"])
        for tier in ("tam", "sam", "som"):
            if tier in ms and ms[tier] is not None:
                ms[tier] = _normalize_metric_dict(ms[tier])
        ms["evidence_status"] = _normalize_enum(
            ms.get("evidence_status"), ("supported", "partial", "estimated", "insufficient_data"), "insufficient_data"
        )
        if ms.get("missing_evidence") is None:
            ms["missing_evidence"] = []
        data["market_size"] = ms

    if isinstance(data.get("market_trends"), list):
        norm_trends = []
        for t in data["market_trends"]:
            if not isinstance(t, dict):
                continue
            item = dict(t)
            item["category"] = _normalize_enum(
                item.get("category"),
                ("industry_trend", "growth_indicator", "technology_change", "consumer_behaviour", "new_entrant_opportunity"),
                "industry_trend",
            )
            item["impact"] = _normalize_enum(
                item.get("impact"), ("positive", "negative", "mixed", "neutral"), "neutral"
            )
            if item.get("year") is not None and not isinstance(item["year"], str):
                item["year"] = str(item["year"])
            norm_trends.append(item)
        data["market_trends"] = norm_trends

    if isinstance(data.get("customer_segments"), list):
        norm_segs = []
        for s in data["customer_segments"]:
            if not isinstance(s, dict):
                continue
            seg = dict(s)
            seg["business_model_type"] = _normalize_enum(
                seg.get("business_model_type"), ("B2B", "B2C", "B2B2C", "Mixed"), "Mixed"
            )
            seg["estimated_attractiveness"] = _normalize_enum(
                seg.get("estimated_attractiveness"), ("High", "Medium", "Low"), "Medium"
            )
            seg["evidence_status"] = _normalize_enum(
                seg.get("evidence_status"), ("supported", "partial", "insufficient_data"), "partial"
            )
            seg["evidence_sources"] = _normalize_source_refs(seg.get("evidence_sources"))
            if isinstance(seg.get("willingness_to_pay"), dict):
                wtp = dict(seg["willingness_to_pay"])
                wtp["evidence_status"] = _normalize_enum(
                    wtp.get("evidence_status"), ("supported", "partial", "insufficient_data"), "insufficient_data"
                )
                seg["willingness_to_pay"] = wtp
            norm_segs.append(seg)
        data["customer_segments"] = norm_segs

    if isinstance(data.get("recommended_target_segment"), dict):
        rec = dict(data["recommended_target_segment"])
        if not rec.get("segment_name"):
            data["recommended_target_segment"] = None
        else:
            rec["evidence_sources"] = _normalize_source_refs(rec.get("evidence_sources"))
            data["recommended_target_segment"] = rec

    for list_key in ("market_opportunities", "market_barriers"):
        if isinstance(data.get(list_key), list):
            norm_factors = []
            for f in data[list_key]:
                if not isinstance(f, dict):
                    continue
                item = dict(f)
                item["level"] = _normalize_enum(item.get("level"), ("High", "Medium", "Low"), "Medium")
                norm_factors.append(item)
            data[list_key] = norm_factors

    if isinstance(data.get("recommendations"), list):
        norm_recs = []
        for r in data["recommendations"]:
            if not isinstance(r, dict):
                continue
            item = dict(r)
            item["priority"] = _normalize_enum(item.get("priority"), ("High", "Medium", "Low"), "Medium")
            norm_recs.append(item)
        data["recommendations"] = norm_recs

    return data


def _call_groq_json(client: Any, system_content: str, prompt: str, max_retries: int = 2) -> str:
    """Call Groq chat completions with low reasoning overhead and retry on transient TPM limits."""
    for attempt in range(max_retries + 1):
        try:
            kwargs: Dict[str, Any] = {
                "model": GROQ_MODEL,
                "messages": [
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 3500,
            }
            if "gpt-oss" in GROQ_MODEL.lower():
                kwargs["reasoning_effort"] = "low"
            response = client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        except Exception as exc:
            err_str = str(exc).lower()
            is_tpm = "rate_limit" in err_str or "429" in err_str or "tokens per minute" in err_str
            if is_tpm and attempt < max_retries:
                time.sleep(5.0)
                continue
            raise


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
        raw_content = _call_groq_json(
            client=client,
            system_content=(
                "You are an evidence-first market research analyst. "
                "Respond strictly with valid JSON matching the requested schema. "
                "Never fabricate numbers or source URLs."
            ),
            prompt=prompt,
        )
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
        if set(missing_keys) != {"customer_segments"} or not isinstance(parsed.get("market_overview"), dict):
            logger.warning("Groq market opportunity output missing required keys: %s", missing_keys)
            raise MarketAnalysisGenerationError(
                f"AI market opportunity output is missing required sections: {', '.join(missing_keys)}."
            )
        parsed["customer_segments"] = []
        parsed["status"] = "partial"
        parsed.setdefault("limitations", [])
        if isinstance(parsed["limitations"], list):
            parsed["limitations"].append(
                "Customer segments were omitted by the AI response; retry Market Opportunity Analysis to regenerate segments."
            )

    # Pass 2: Generate trends, opportunities, barriers, entry assessment, recommendations,
    # and recommended_target_segment if any were omitted or left empty in Pass 1.
    needs_strategy_pass = any(
        not parsed.get(k)
        for k in ("market_trends", "market_opportunities", "market_barriers", "recommendations")
    ) or not (
        isinstance(parsed.get("recommended_target_segment"), dict)
        and parsed["recommended_target_segment"].get("segment_name")
    )

    if needs_strategy_pass:
        segment_names = [
            s.get("segment_name")
            for s in (parsed.get("customer_segments") or [])
            if isinstance(s, dict) and s.get("segment_name")
        ]
        need_rec_seg = not (
            isinstance(parsed.get("recommended_target_segment"), dict)
            and parsed["recommended_target_segment"].get("segment_name")
        )
        strategy_prompt = _build_trends_and_strategy_prompt(
            idea=idea,
            sources=sources,
            segment_names=segment_names,
            need_recommended_segment=need_rec_seg,
        )
        try:
            strategy_raw = _call_groq_json(
                client=client,
                system_content=(
                    "You are a startup market strategist. "
                    "Respond strictly with valid JSON matching the schema. "
                    "Never invent source URLs."
                ),
                prompt=strategy_prompt,
            )
            strategy_parsed = _extract_json_payload(strategy_raw)
            for list_key in ("market_trends", "market_opportunities", "market_barriers", "recommendations"):
                if not parsed.get(list_key) and isinstance(strategy_parsed.get(list_key), list):
                    parsed[list_key] = strategy_parsed[list_key]
            if need_rec_seg and isinstance(strategy_parsed.get("recommended_target_segment"), dict):
                parsed["recommended_target_segment"] = strategy_parsed["recommended_target_segment"]
            if isinstance(strategy_parsed.get("market_entry_assessment"), dict):
                existing_mea = parsed.get("market_entry_assessment")
                if not isinstance(existing_mea, dict) or not existing_mea.get("recommended_entry_approach"):
                    parsed["market_entry_assessment"] = strategy_parsed["market_entry_assessment"]
            if isinstance(strategy_parsed.get("limitations"), list):
                existing_lims = parsed.get("limitations") if isinstance(parsed.get("limitations"), list) else []
                parsed["limitations"] = list(dict.fromkeys([*existing_lims, *strategy_parsed["limitations"]]))
        except Exception as exc:
            logger.warning("Secondary trends/strategy pass failed (%s); preserving Pass 1 results.", type(exc).__name__)
            is_partial = True
            existing_lims = parsed.get("limitations") if isinstance(parsed.get("limitations"), list) else []
            existing_lims.append(
                "Market trends, entry barriers, or recommendations could not be fully generated on this run."
            )
            parsed["limitations"] = existing_lims

    try:
        # Ensure defaults exist before strict Pydantic validation
        normalized_parsed = _normalize_llm_payload(parsed)
        normalized_parsed.setdefault("research_queries_used", queries_used)
        normalized_parsed.setdefault("sources", [])
        result = MarketOpportunityResult.model_validate(normalized_parsed)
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
