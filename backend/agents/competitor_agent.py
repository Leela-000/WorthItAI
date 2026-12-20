import os
import json
import logging
import re

from pathlib import Path
from typing import Any
from urllib.parse import urlparse, urlsplit, urlunsplit

from dotenv import load_dotenv
from groq import Groq
from fastapi.encoders import jsonable_encoder

from agents.web_search import search_web


class CompetitorAnalysisError(Exception):
    """Raised when competitor analysis fails."""
    pass


# ==================================================
# CONFIGURATION
# ==================================================

env_path = Path(__file__).resolve().parents[1] / ".env"
load_dotenv(env_path)

logger = logging.getLogger(__name__)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
)

client = Groq(api_key=GROQ_API_KEY, timeout=60.0) if GROQ_API_KEY else None

MAX_SOURCES = 6
MAX_SOURCE_CHARS = 700
MAX_COMPLETION_TOKENS = 3500


def _get_groq_client():
    global client
    if client is not None:
        return client
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        return None
    client = Groq(api_key=api_key, timeout=60.0)
    return client


def _canonical_url(url: str) -> str:
    if not url or not isinstance(url, str):
        return ""
    try:
        parsed = urlsplit(url.strip())
        scheme = "https" if parsed.scheme.lower() in {"http", "https"} else parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = parsed.path.rstrip("/")
        return urlunsplit((scheme, netloc, path, parsed.query, ""))
    except Exception:
        return url.strip().rstrip("/")


# ==================================================
# JSON NORMALIZATION
# ==================================================

def _to_jsonable(value: Any) -> Any:

    if value is None:
        return None

    try:
        return jsonable_encoder(value)

    except Exception:

        if hasattr(value, "model_dump"):
            return value.model_dump(mode="json")

        if hasattr(value, "dict"):
            return value.dict()

        return value


# ==================================================
# NORMALIZE STARTUP IDEA
# ==================================================

def _normalize_idea(idea: Any) -> dict:

    idea = _to_jsonable(idea)

    if isinstance(idea, dict):
        return idea

    if isinstance(idea, str):

        try:
            parsed = json.loads(idea)

            if isinstance(parsed, dict):
                return parsed

        except json.JSONDecodeError:
            pass

        return {
            "startup_name": "Unknown",
            "industry": "Unknown",
            "problem": idea,
            "solution": idea,
            "target_audience": "Unknown",
            "summary": idea
        }

    return {}


# ==================================================
# NORMALIZE RESEARCH SOURCES
# ==================================================

def _normalize_sources(sources: Any) -> list:

    sources = _to_jsonable(sources)

    if isinstance(sources, dict):

        sources = (
            sources.get("results")
            or sources.get("sources")
            or sources.get("data")
            or [sources]
        )

    if not isinstance(sources, list):
        return []

    normalized = []
    seen_urls = set()

    for source in sources:

        if isinstance(source, str):

            url = source.strip()
            title = "Research source"
            content = ""

        elif isinstance(source, dict):

            url = (
                source.get("url")
                or source.get("link")
                or source.get("href")
            )

            title = str(
                source.get("title")
                or source.get("name")
                or "Research source"
            )[:150]

            content = str(
                source.get("content")
                or source.get("snippet")
                or source.get("description")
                or ""
            )

        else:
            continue

        if not url:
            continue

        url = str(url).strip()
        parsed_url = urlparse(url)

        if parsed_url.scheme not in ("http", "https"):
            continue

        if not parsed_url.netloc:
            continue

        normalized_url = url.rstrip("/")

        if normalized_url in seen_urls:
            continue

        normalized.append({
            "title": title,
            "url": url,
            "content": content[:MAX_SOURCE_CHARS],
            "source": source.get("source") or parsed_url.netloc.lower().removeprefix("www."),
            "published_date": source.get("published_date") or source.get("publishedDate"),
        })

        seen_urls.add(normalized_url)

    return normalized


# ==================================================
# PRIORITIZE RELEVANT SOURCES
# ==================================================

def _prioritize_sources(
    sources: list,
    idea: dict
) -> list:

    idea_text = " ".join([
        str(idea.get("industry", "")),
        str(idea.get("solution", "")),
        str(idea.get("problem", "")),
        str(idea.get("target_audience", ""))
    ]).casefold()

    keywords = [
        word for word in idea_text.split()
        if len(word) > 3
    ]

    competitor_terms = [
        "competitor",
        "alternative",
        "pricing",
        "features",
        "product",
        "platform",
        "software",
        "company",
        "apps"
    ]

    scored_sources = []

    for source in sources:

        searchable = (
            source.get("title", "") + " " +
            source.get("content", "") + " " +
            source.get("url", "")
        ).casefold()

        score = 0

        for keyword in keywords:

            if keyword in searchable:
                score += 2

        for term in competitor_terms:

            if term in searchable:
                score += 2

        scored_sources.append((score, source))

    scored_sources.sort(
        key=lambda item: item[0],
        reverse=True
    )

    return [
        source
        for score, source in scored_sources[:MAX_SOURCES]
    ]


# ==================================================
# SEARCH FOR ADDITIONAL COMPETITORS
# ==================================================

def _search_competitors(idea: dict) -> list:

    industry = str(idea.get("industry", "")).strip()
    solution = str(idea.get("solution", "") or idea.get("summary", "")).strip()
    target = str(idea.get("target_audience", "")).strip()

    solution_short = " ".join(solution.split()[:10])
    target_short = " ".join(target.split()[:6])

    queries = [
        f"{solution_short or industry} competitors alternatives {target_short}".strip(),
        f"{solution_short or industry} pricing plans features comparison".strip(),
    ]

    all_sources = []
    valid_queries = [q for q in queries if q]
    if valid_queries:
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=len(valid_queries)) as pool:
            futures = [(q, pool.submit(search_web, q)) for q in valid_queries]
            for query, fut in futures:
                try:
                    results = fut.result()
                    all_sources.extend(_normalize_sources(results))
                except Exception:
                    logger.exception("Additional competitor research failed for query: %s", query)

    deduped = []
    seen = set()
    for src in all_sources:
        key = _canonical_url(src.get("url", ""))
        if not key or key in seen:
            continue
        seen.add(key)
        deduped.append(src)

    logger.info(
        "Additional competitor search returned %s sources.",
        len(deduped)
    )
    return deduped


# ==================================================
# COMBINE AND DEDUPLICATE SOURCES
# ==================================================

def _combine_sources(
    existing_sources: Any,
    idea: dict
) -> list:

    original_sources = _normalize_sources(existing_sources)
    additional_sources = _search_competitors(idea)

    combined = []
    seen_urls = set()

    for source in original_sources + additional_sources:

        normalized_url = source["url"].rstrip("/")

        if normalized_url in seen_urls:
            continue

        combined.append(source)
        seen_urls.add(normalized_url)

    selected = _prioritize_sources(combined, idea)

    logger.info(
        "Competitor research: %s existing, %s additional, %s selected.",
        len(original_sources),
        len(additional_sources),
        len(selected)
    )

    return selected


# ==================================================
# PARSE GROQ RESPONSE
# ==================================================

def _parse_json_response(response: str) -> dict:

    if not response:
        raise ValueError("Empty response from Groq.")

    cleaned = response.strip()

    if cleaned.startswith("```"):

        cleaned = (
            cleaned
            .replace("```json", "")
            .replace("```", "")
            .strip()
        )

    try:

        result = json.loads(cleaned)

        if isinstance(result, dict):
            return result

    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("Groq did not return valid JSON.")

    result = json.loads(cleaned[start:end + 1])

    if not isinstance(result, dict):
        raise ValueError("Invalid JSON response structure.")

    return result


# ==================================================
# BUILD ANALYSIS PROMPT
# ==================================================

def _build_analysis_prompt(
    idea: dict,
    sources: list,
    customer_segments: Any = None,
    recommended_target_segment: Any = None
) -> str:
    raw_segments = _to_jsonable(customer_segments) or []
    compact_segments = [
        {
            "segment_name": s.get("segment_name"),
            "business_model_type": s.get("business_model_type"),
            "needs": (s.get("needs") or [])[:3],
            "pain_points": (s.get("pain_points") or [])[:3],
        }
        for s in raw_segments
        if isinstance(s, dict)
    ]
    rec_seg = _to_jsonable(recommended_target_segment)
    compact_rec = (
        {"segment_name": rec_seg.get("segment_name"), "rationale": rec_seg.get("rationale")}
        if isinstance(rec_seg, dict) and rec_seg.get("segment_name")
        else None
    )

    prompt_data = {
        "startup_idea": idea,
        "customer_segments": compact_segments,
        "recommended_target_segment": compact_rec,
        "research_sources": sources
    }

    return f"""
You are conducting competitor research for a startup.

Analyze ONLY the submitted startup idea using the supplied
research sources.

STARTUP AND RESEARCH DATA:

{json.dumps(prompt_data, ensure_ascii=False, default=str)}

IMPORTANT INSTRUCTIONS:

1. Identify up to five relevant competitors explicitly mentioned in `research_sources`.
2. Never include the submitted startup as a competitor.
3. Every competitor, market gap, and pricing link must cite exact URLs from `research_sources`.
4. Classify competitors as Direct, Indirect, or Adjacent.
5. Do not invent companies, products, features, prices or customers. Unknown features must not be described as missing.
6. Third-party pricing must be labelled `unverified` (never `verified`). If pricing is unavailable, set `starting_price` and `currency` to null.
7. Compare competitors with the actual submitted startup idea without assuming unstated features. Label additional proposed features with `"future_extension": true`.
8. Populate `market_gaps` (2-3 evidence-backed gaps observed in `research_sources` or competitor coverage, each citing exact `source_urls` from `research_sources` and marked `confidence: "low"`).
9. Populate `differentiation_opportunities` (2-3 concrete opportunities for this startup where `supporting_gap` matches the exact `gap` string of a `market_gaps` item above).
10. Never reuse gaps from another startup or introduce unrelated industries. Use concise descriptions and return valid JSON only.

COMPETITOR TYPES:

Direct:
A product that solves substantially the same problem for similar customers.

Indirect:
A different product or method that helps customers solve the same problem.

Adjacent:
A related product serving a nearby customer need or market.

Return the following JSON structure:

{{
  "competitors": [
    {{
      "company": "Company name",
      "competitor_type": "Direct",
      "website": null,
      "description": "Factual description",
      "products": [],
      "features": [],
      "pricing": {{
        "starting_price": null,
        "currency": null,
        "pricing_model": "Unknown",
        "pricing_details": "Pricing not established",
        "pricing_source_url": null,
        "verification_status": "not_found"
      }},
      "target_customers": "Supported customer segment",
      "strengths": [],
      "weaknesses": [],
      "source_urls": []
    }}
  ],
  "comparison": [
    {{
      "competitor": "Company name",
      "features": [],
      "target_customers": "Customer segment",
      "positioning": "Market positioning",
      "comparison_with_idea": "Evidence-based comparison"
    }}
  ],
  "market_gaps": [
    {{
      "gap": "Potential market gap",
      "affected_customers": "Affected customers",
      "evidence": "Supporting evidence",
      "source_urls": [],
      "confidence": "low"
    }}
  ],
  "differentiation_opportunities": [
    {{
      "opportunity": "Specific opportunity",
      "explanation": "Explanation",
      "target_customers": "Relevant customers",
      "rationale": "Connection to submitted idea",
      "supporting_gap": "Related market gap",
      "future_extension": false
    }}
  ],
  "limitations": []
}}
"""


# ==================================================
# CHECK WHETHER SOURCE SUPPORTS A COMPANY
# ==================================================

def _source_mentions_company(
    company: str,
    source: dict
) -> bool:

    company = company.casefold().strip()

    if len(company) < 3:
        return False

    searchable_text = " ".join([
        source.get("title", ""),
        source.get("content", ""),
        source.get("url", "")
    ]).casefold()

    return company in searchable_text


# ==================================================
# CHECK IDEA TOPIC RELEVANCE
# ==================================================

def _is_financial_topic(text: str) -> bool:

    financial_terms = [
        "budget",
        "budgeting",
        "expense",
        "expenses",
        "spending",
        "financial",
        "finance",
        "money management",
        "personal finance",
        "transaction",
        "transactions",
        "banking",
        "payment",
        "payments",
        "hostel costs",
        "shared costs"
    ]

    text = str(text).casefold()

    return any(
        term in text
        for term in financial_terms
    )


def _idea_context(idea: dict) -> str:

    return " ".join([
        str(idea.get("industry", "")),
        str(idea.get("problem", "")),
        str(idea.get("solution", "")),
        str(idea.get("target_audience", "")),
        str(idea.get("summary", ""))
    ]).casefold()


# ==================================================
# VALIDATE COMPETITOR RESULTS
# ==================================================

def _validate_grounding(
    result: dict,
    sources: list,
    idea: dict
) -> dict:

    source_lookup = {
        _canonical_url(source["url"]): source
        for source in sources
        if source.get("url")
    }

    startup_name = str(
        idea.get("startup_name", "")
    ).strip().casefold()

    idea_context = _idea_context(idea)
    idea_is_financial = _is_financial_topic(idea_context)

    # ----------------------------------------------
    # COMPETITOR VALIDATION
    # ----------------------------------------------

    competitors = result.get("competitors", [])

    if not isinstance(competitors, list):
        competitors = []

    verified_competitors = []
    seen_companies = set()

    for competitor in competitors:

        if not isinstance(competitor, dict):
            continue

        company = str(
            competitor.get("company", "")
        ).strip()

        if not company:
            continue

        company_key = company.casefold()

        if company_key == startup_name:
            continue

        if company_key in seen_companies:
            continue

        source_urls = competitor.get("source_urls", [])

        if isinstance(source_urls, str):
            source_urls = [source_urls]

        if not isinstance(source_urls, list):
            source_urls = []

        verified_urls = []

        for url in source_urls:

            if not isinstance(url, str):
                continue

            normalized_url = _canonical_url(url)
            source = source_lookup.get(normalized_url)

            if source and _source_mentions_company(company, source):
                verified_urls.append(source["url"])

        if not verified_urls:

            for source in sources:

                if _source_mentions_company(company, source):
                    verified_urls.append(source["url"])

        if not verified_urls:

            logger.warning(
                "Competitor rejected because no supporting source was found: %s",
                company
            )

            continue

        competitor["company"] = company

        competitor["source_urls"] = list(
            dict.fromkeys(verified_urls)
        )

        competitor["website"] = None

        competitor_type = competitor.get(
            "competitor_type",
            "Indirect"
        )

        if competitor_type not in (
            "Direct",
            "Indirect",
            "Adjacent"
        ):
            competitor_type = "Indirect"

        competitor["competitor_type"] = competitor_type

        for field in (
            "products",
            "features",
            "strengths",
            "weaknesses"
        ):

            value = competitor.get(field, [])

            if not isinstance(value, list):
                value = []

            competitor[field] = [
                str(item).strip()
                for item in value
                if item
            ]

        # ------------------------------------------
        # PRICING VALIDATION
        # ------------------------------------------

        pricing = competitor.get("pricing")

        if not isinstance(pricing, dict):
            pricing = {}

        pricing_url = pricing.get("pricing_source_url")

        normalized_pricing_url = (
            _canonical_url(pricing_url)
            if isinstance(pricing_url, str)
            else None
        )

        price_source = source_lookup.get(
            normalized_pricing_url
        )

        if not price_source:

            pricing["starting_price"] = None
            pricing["currency"] = None
            pricing["pricing_source_url"] = None
            pricing["pricing_model"] = "Unknown"
            pricing["verification_status"] = "not_found"

            pricing["pricing_details"] = (
                "No supplied research source verifies pricing."
            )

        else:

            source_content = price_source.get(
                "content", ""
            )

            has_price_evidence = bool(
                re.search(
                    r"(\$|₹|€|£|USD|INR)\s?\d"
                    r"|\d[\d,.]*\s?(USD|INR|EUR|GBP)",
                    source_content,
                    re.IGNORECASE
                )
            )

            if not has_price_evidence:

                pricing["starting_price"] = None
                pricing["currency"] = None
                pricing["verification_status"] = "not_found"

                pricing["pricing_details"] = (
                    "The supplied source does not contain "
                    "a verifiable numeric price."
                )

            else:

                pricing["pricing_source_url"] = price_source["url"]
                pricing["verification_status"] = "unverified"

                pricing["pricing_details"] = str(
                    pricing.get("pricing_details")
                    or "Pricing appears in research but "
                       "requires official verification."
                )

        if pricing.get("verification_status") == "verified":
            pricing["verification_status"] = "unverified"

        if pricing.get("starting_price") is None:
            pricing["currency"] = None

        competitor["pricing"] = pricing

        verified_competitors.append(competitor)
        seen_companies.add(company_key)

    result["competitors"] = verified_competitors

    logger.info(
        "Competitor validation retained %s competitors.",
        len(verified_competitors)
    )

    # ----------------------------------------------
    # COMPARISON VALIDATION
    # ----------------------------------------------

    known_competitors = {
        item["company"].casefold()
        for item in verified_competitors
    }

    comparison = result.get("comparison", [])

    if not isinstance(comparison, list):
        comparison = []

    result["comparison"] = [
        item
        for item in comparison
        if isinstance(item, dict)
        and str(
            item.get("competitor", "")
        ).strip().casefold() in known_competitors
    ]

    # ----------------------------------------------
    # MARKET GAP VALIDATION
    # ----------------------------------------------

    market_gaps = result.get("market_gaps", [])

    if not isinstance(market_gaps, list):
        market_gaps = []

    valid_gaps = []

    for gap in market_gaps:

        if not isinstance(gap, dict):
            continue

        gap_text = " ".join([
            str(gap.get("gap", "")),
            str(gap.get("affected_customers", "")),
            str(gap.get("evidence", ""))
        ])

        # Reject financial gaps for non-financial startups.
        if (
            not idea_is_financial
            and _is_financial_topic(gap_text)
        ):

            logger.warning(
                "Rejected unrelated financial market gap for startup: %s",
                idea.get("startup_name", "Unknown")
            )

            continue

        urls = gap.get("source_urls", [])

        if isinstance(urls, str):
            urls = [urls]

        if not isinstance(urls, list):
            urls = []

        verified_urls = [
            source_lookup[_canonical_url(url)]["url"]
            for url in urls
            if isinstance(url, str)
            and _canonical_url(url) in source_lookup
        ]

        gap["source_urls"] = list(
            dict.fromkeys(verified_urls)
        )

        if not verified_urls:
            continue

        gap["confidence"] = "low"
        gap["validation_required"] = True

        gap["evidence_status"] = (
            "source_available_validation_required"
        )

        valid_gaps.append(gap)

    result["market_gaps"] = valid_gaps

    # ----------------------------------------------
    # DIFFERENTIATION VALIDATION
    # ----------------------------------------------

    opportunities = result.get(
        "differentiation_opportunities",
        []
    )

    if not isinstance(opportunities, list):
        opportunities = []

    valid_opportunities = []

    valid_gap_names = {
        str(gap.get("gap", "")).strip().casefold()
        for gap in valid_gaps
        if isinstance(gap, dict)
    }

    for opportunity in opportunities:

        if not isinstance(opportunity, dict):
            continue

        opportunity_text = " ".join([
            str(opportunity.get("opportunity", "")),
            str(opportunity.get("explanation", "")),
            str(opportunity.get("rationale", "")),
            str(opportunity.get("target_customers", ""))
        ])

        # Reject unrelated financial opportunities.
        if (
            not idea_is_financial
            and _is_financial_topic(opportunity_text)
        ):

            logger.warning(
                "Rejected unrelated financial opportunity for startup: %s",
                idea.get("startup_name", "Unknown")
            )

            continue

        supporting_gap = str(
            opportunity.get("supporting_gap", "")
        ).strip().casefold()

        # Keep an opportunity only when it refers to
        # a market gap that passed validation.
        if not supporting_gap:
            continue

        matched_gap = (
            supporting_gap in valid_gap_names
            or any(
                supporting_gap in gap_name or gap_name in supporting_gap
                for gap_name in valid_gap_names
            )
        )
        if not matched_gap:
            continue

        opportunity["validation_required"] = True

        if not isinstance(
            opportunity.get("future_extension"),
            bool
        ):
            opportunity["future_extension"] = False

        valid_opportunities.append(opportunity)

    result["differentiation_opportunities"] = (
        valid_opportunities
    )

    # ----------------------------------------------
    # LIMITATIONS
    # ----------------------------------------------

    limitations = result.get("limitations", [])

    if not isinstance(limitations, list):
        limitations = []

    limitations.extend([
        "Competitor official websites have not been independently verified.",
        "Third-party pricing remains unverified.",
        "Market-gap claims require customer and competitor validation.",
        "Competitor feature availability may change over time."
    ])

    result["limitations"] = list(
        dict.fromkeys(limitations)
    )

    return result


# ==================================================
# COMPLETE ANALYSIS SECTIONS
# ==================================================

def _complete_analysis_sections(
    idea: dict,
    result: dict,
    sources: list
) -> dict:

    def clean_text(
        value,
        default="Not established by available research."
    ):

        if value is None:
            return default

        text = re.sub(
            r"\s+",
            " ",
            str(value)
        ).strip()

        text = text.strip(" .;")

        return text if text else default

    def lower_first(
        value,
        default="Not established by available research."
    ):

        text = clean_text(value, default)

        if text:
            return text[0].lower() + text[1:]

        return text

    startup_name = clean_text(
        idea.get("startup_name"),
        "The startup"
    )

    target_audience = lower_first(
        idea.get("target_audience"),
        "the identified target customers"
    )

    solution = lower_first(
        idea.get("solution"),
        "its proposed solution"
    )

    competitors = result.get("competitors", [])

    if not isinstance(competitors, list):
        competitors = []

    # ----------------------------------------------
    # 1. GENERATE COMPARISONS
    # ----------------------------------------------

    existing_comparison_map = {
        clean_text(item.get("competitor"), "").casefold(): item
        for item in (result.get("comparison") or [])
        if isinstance(item, dict) and item.get("competitor")
    }

    comparison = []

    for competitor in competitors:

        if not isinstance(competitor, dict):
            continue

        company = clean_text(
            competitor.get("company"),
            "Unknown competitor"
        )

        features = competitor.get("features", [])

        if not isinstance(features, list):
            features = []

        features = [
            clean_text(feature, "")
            for feature in features
            if feature
        ]

        features = [
            feature for feature in features
            if feature
        ]

        if features:

            feature_text = ", ".join(features)

        else:

            feature_text = (
                "no specific features established "
                "by the available research"
            )

        existing_comp = existing_comparison_map.get(company.casefold(), {})
        raw_positioning = existing_comp.get("positioning")
        positioning = clean_text(
            raw_positioning or competitor.get("description"),
            "Its positioning is not established by available research."
        )

        raw_comparison = clean_text(existing_comp.get("comparison_with_idea"), "")
        if raw_comparison and raw_comparison != "Not established by available research.":
            comparison_text = raw_comparison
            if "not establish" not in comparison_text.lower() and "undocumented" not in comparison_text.lower():
                comparison_text = (
                    f"{comparison_text}. Undocumented features are not assumed absent without further verification."
                )
        else:
            comparison_text = (
                f"{company} is documented as offering {feature_text}. "
                f"{startup_name} proposes {solution} for {target_audience}. "
                f"The available sources do not establish whether {company} "
                "supports all of these specific workflows. Further product "
                "testing is required before claiming a competitive advantage."
            )

        comparison.append({
            "competitor": company,
            "competitor_type": competitor.get("competitor_type", "Indirect"),
            "products": competitor.get("products", []),
            "features": features,
            "target_customers": clean_text(
                existing_comp.get("target_customers") or competitor.get("target_customers")
            ),
            "positioning": positioning,
            "comparison_with_idea": comparison_text
        })

    result["comparison"] = comparison

    # ----------------------------------------------
    # 2. DO NOT INVENT MARKET GAPS
    # ----------------------------------------------

    # Only retain market gaps that passed source validation.
    # No generic or startup-specific fallback gaps are created.

    market_gaps = result.get("market_gaps", [])

    if not isinstance(market_gaps, list):
        market_gaps = []

    result["market_gaps"] = [
        gap
        for gap in market_gaps
        if isinstance(gap, dict)
    ]

    # ----------------------------------------------
    # 3. DO NOT INVENT DIFFERENTIATION OPPORTUNITIES
    # ----------------------------------------------

    # Opportunities must come from the AI analysis and
    # must be linked to a validated market gap.

    opportunities = result.get(
        "differentiation_opportunities",
        []
    )

    if not isinstance(opportunities, list):
        opportunities = []

    valid_gap_names = {
        str(gap.get("gap", "")).strip().casefold()
        for gap in result["market_gaps"]
    }

    result["differentiation_opportunities"] = [
        opportunity
        for opportunity in opportunities
        if (
            isinstance(opportunity, dict)
            and any(
                str(opportunity.get("supporting_gap", "")).strip().casefold() in gap_name
                or gap_name in str(opportunity.get("supporting_gap", "")).strip().casefold()
                for gap_name in valid_gap_names
                if str(opportunity.get("supporting_gap", "")).strip()
            )
        )
    ]

    logger.info(
        "Analysis sections completed: "
        "comparisons=%s, market_gaps=%s, "
        "differentiation=%s",

        len(result.get("comparison", [])),
        len(result.get("market_gaps", [])),
        len(result.get("differentiation_opportunities", []))
    )

    return result


# ==================================================
# HANDLE INCOMPLETE ANALYSIS
# ==================================================

def _add_hypothesis_sections(
    idea: dict,
    result: dict
) -> dict:

    limitations = result.get("limitations", [])

    if not isinstance(limitations, list):
        limitations = []

    if not result.get("competitors"):

        limitations.append(
            "No competitors passed the available evidence validation."
        )

    if not result.get("market_gaps"):

        limitations.append(
            "No sufficiently supported market gaps were identified."
        )

    if not result.get("differentiation_opportunities"):

        limitations.append(
            "No sufficiently specific differentiation opportunities were established."
        )

    result["limitations"] = list(
        dict.fromkeys(limitations)
    )

    return result


# ==================================================
# MAIN COMPETITOR ANALYSIS FUNCTION
# ==================================================

def analyze_competitors(
    extracted_details: Any,
    customer_segments: Any = None,
    recommended_target_segment: Any = None,
    existing_sources: Any = None
) -> dict:

    idea = _normalize_idea(extracted_details)

    empty_result = {
        "status": "partial",
        "competitors": [],
        "comparison": [],
        "market_gaps": [],
        "differentiation_opportunities": [],
        "limitations": [],
        "sources": []
    }

    if not idea:

        empty_result["status"] = "error"
        empty_result["error"] = (
            "Startup idea details are missing."
        )

        return empty_result

    groq_client = _get_groq_client()
    if groq_client is None:

        empty_result["status"] = "error"
        empty_result["error"] = (
            "GROQ_API_KEY is missing from the environment."
        )

        return empty_result

    try:

        # ------------------------------------------
        # STEP 1: COLLECT RESEARCH
        # ------------------------------------------

        sources = _combine_sources(
            existing_sources,
            idea
        )

        empty_result["sources"] = sources

        if not sources:

            empty_result["status"] = "error"
            empty_result["limitations"].append(
                "No usable competitor research sources were found."
            )

            empty_result["error"] = (
                "Competitor analysis requires research sources."
            )

            return empty_result

        # ------------------------------------------
        # STEP 2: BUILD PROMPT
        # ------------------------------------------

        prompt = _build_analysis_prompt(
            idea=idea,
            sources=sources,
            customer_segments=customer_segments,
            recommended_target_segment=recommended_target_segment
        )

        logger.info(
            "Sending competitor analysis request to Groq. "
            "Model: %s | Sources: %s",
            GROQ_MODEL,
            len(sources)
        )

        # ------------------------------------------
        # STEP 3: GENERATE ANALYSIS (with brief retry on TPM limit)
        # ------------------------------------------

        response = None
        for attempt in range(3):
            try:
                groq_kwargs = {
                    "model": GROQ_MODEL,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are an evidence-based startup "
                                "competitor research analyst. "
                                "Identify real companies mentioned in "
                                "the supplied sources. "
                                "Analyze only the submitted startup idea. "
                                "Never reuse another startup's market gaps. "
                                "Return valid JSON only. "
                                "Never invent evidence."
                            )
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.2,
                    "max_completion_tokens": MAX_COMPLETION_TOKENS,
                    "response_format": {"type": "json_object"},
                }
                if "gpt-oss" in GROQ_MODEL.lower():
                    groq_kwargs["reasoning_effort"] = "low"
                response = groq_client.chat.completions.create(**groq_kwargs)
                break
            except Exception as api_exc:
                err_txt = str(api_exc).lower()
                if attempt < 2 and ("rate_limit" in err_txt or "429" in err_txt or "tokens per minute" in err_txt):
                    import time
                    time.sleep(5.0)
                    continue
                raise

        response_text = response.choices[0].message.content

        if not response_text:

            raise CompetitorAnalysisError(
                "Groq returned an empty response."
            )

        logger.info(
            "Groq competitor analysis response received. "
            "Response length: %s characters.",
            len(response_text)
        )

        # ------------------------------------------
        # STEP 4: PARSE JSON
        # ------------------------------------------

        result = _parse_json_response(response_text)

        # ------------------------------------------
        # STEP 5: ATTACH SOURCES
        # ------------------------------------------

        result["sources"] = sources

        result.setdefault("competitors", [])
        result.setdefault("comparison", [])
        result.setdefault("market_gaps", [])
        result.setdefault("differentiation_opportunities", [])
        result.setdefault("limitations", [])

        # ------------------------------------------
        # STEP 6: VALIDATE EVIDENCE
        # ------------------------------------------

        result = _validate_grounding(
            result,
            sources,
            idea
        )

        # ------------------------------------------
        # STEP 7: COMPLETE ANALYSIS SECTIONS
        # ------------------------------------------

        result = _complete_analysis_sections(
            idea,
            result,
            sources
        )

        # ------------------------------------------
        # STEP 8: HANDLE INCOMPLETE ANALYSIS
        # ------------------------------------------

        result = _add_hypothesis_sections(
            idea,
            result
        )

        # ------------------------------------------
        # STEP 9: DETERMINE STATUS
        # ------------------------------------------

        main_sections = [
            "competitors",
            "comparison",
            "market_gaps",
            "differentiation_opportunities"
        ]

        all_sections_present = all(
            result.get(section)
            for section in main_sections
        )

        has_unvalidated_hypotheses = any(
            item.get("validation_required") is True

            for section in (
                "market_gaps",
                "differentiation_opportunities"
            )

            for item in result.get(section, [])

            if isinstance(item, dict)
        )

        result["status"] = (
            "partial"
            if (
                not all_sections_present
                or has_unvalidated_hypotheses
            )
            else "completed"
        )

        # ------------------------------------------
        # STEP 10: LOG FINAL RESULTS
        # ------------------------------------------

        logger.info(
            "Competitor analysis finished. "
            "Competitors: %s | Comparisons: %s | "
            "Market gaps: %s | Differentiation opportunities: %s | "
            "Status: %s",

            len(result.get("competitors", [])),
            len(result.get("comparison", [])),
            len(result.get("market_gaps", [])),
            len(result.get("differentiation_opportunities", [])),
            result["status"]
        )

        return result

    except Exception as exc:

        logger.exception(
            "Competitor analysis failed."
        )

        empty_result["status"] = "error"
        empty_result["error"] = str(exc)

        empty_result["limitations"].append(
            "Competitor analysis could not be completed."
        )

        return empty_result