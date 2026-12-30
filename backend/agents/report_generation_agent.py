"""
Milestone 4 – Dedicated Report Generation Agent.

Consumes already-generated outputs from WorthIt AI's existing agents (saved DB
records and/or frontend-provided results) and synthesizes a concise, structured,
founder-friendly validation report.

Design guarantees:
- NEVER reruns Market Opportunity, Competitor, SWOT, MVP, or GTM agents.
- Zero LLM / Tavily API calls (immune to Groq rate limits, fast, deterministic).
- 100% faithful to available data: never invents statistics, competitors,
  risk scores, market shares, or source URLs.
- Clearly marks missing, incomplete, or rate-limited sections.
- Deduplicates research resources and generates chart specifications ONLY when
  real underlying numeric values or factual counts support them.
"""

from collections import Counter
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse, urlsplit, urlunsplit

from agents.swot_risk_analysis import (
    RATE_LIMIT_USER_MESSAGE,
    sanitize_swot_error_message,
)
from report_module.schemas import (
    ReportChartDatum,
    ReportChartSpec,
    ReportCompetitorAnalysis,
    ReportCompetitorRow,
    ReportExecutiveSummary,
    ReportFinalAssessment,
    ReportGtmChannelRow,
    ReportGtmPhase,
    ReportGtmSection,
    ReportIdeaOverview,
    ReportMarketOpportunity,
    ReportMarketSizeRow,
    ReportModuleStatus,
    ReportMvpFeatureRow,
    ReportMvpSection,
    ReportResourceItem,
    ReportRiskRow,
    ReportSegmentRow,
    ReportSwotAnalysis,
    ReportSwotBullet,
    ReportTrendItem,
    StructuredValidationReport,
)


class InvalidReportInputError(ValueError):
    """Raised when there is not enough startup idea context to build a report."""


_UNICODE_REPLACEMENTS = str.maketrans(
    {
        "\u202f": " ",
        "\u00a0": " ",
        "\u2009": " ",
        "\u200b": "",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": " - ",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2026": "...",
    }
)


def clean_text(value: Any, max_len: Optional[int] = None) -> str:
    if value is None:
        return ""
    text = str(value).translate(_UNICODE_REPLACEMENTS)
    # Strip stray markdown heading markers from raw scraped web snippets
    text = re.sub(r"(?:^|\s)#{1,6}\s+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    if max_len and len(text) > max_len:
        cut = text[: max_len - 3].rsplit(" ", 1)[0]
        return (cut if len(cut) > max_len // 2 else text[: max_len - 3]).rstrip() + "..."
    return text


def _canonical_url(url: Any) -> str:
    if not url or not isinstance(url, str):
        return ""
    raw = url.strip()
    try:
        parsed = urlsplit(raw)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
            return ""
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]
        path = parsed.path.rstrip("/")
        return urlunsplit(("https", netloc, path, parsed.query, ""))
    except Exception:
        return ""


def _is_valid_http_url(url: Any) -> bool:
    if not url or not isinstance(url, str):
        return False
    try:
        parsed = urlparse(url.strip())
        return parsed.scheme.lower() in {"http", "https"} and bool(parsed.netloc)
    except Exception:
        return False


def _domain_from_url(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def _unwrap_dict(value: Any, nested_key: str) -> Optional[Dict[str, Any]]:
    if value is None:
        return None
    if hasattr(value, "model_dump"):
        value = value.model_dump(mode="json")
    if not isinstance(value, dict):
        return None
    inner = value.get(nested_key)
    if isinstance(inner, dict):
        return inner
    return value


def _to_base_amount(metric: Dict[str, Any]) -> Optional[float]:
    raw_val = metric.get("value")
    if raw_val is None:
        return None
    try:
        val = float(raw_val)
    except (TypeError, ValueError):
        return None
    if val <= 0:
        return None
    unit = str(metric.get("unit") or "").lower()
    if "trillion" in unit:
        return val * 1_000_000_000_000
    if "billion" in unit:
        return val * 1_000_000_000
    if "million" in unit:
        return val * 1_000_000
    if "thousand" in unit:
        return val * 1_000
    return val


def _format_evidence_label(status: Optional[str]) -> str:
    mapping = {
        "supported": "Source-backed",
        "partial": "Partial source data",
        "estimated": "Modeled estimate",
        "insufficient_data": "Insufficient data",
    }
    return mapping.get(str(status or "").lower(), "Not specified")


def _format_estimation_type(est_type: Optional[str]) -> str:
    mapping = {
        "directly_reported": "Directly reported",
        "calculated": "Calculated from sources",
        "estimated": "Modeled estimate",
    }
    return mapping.get(str(est_type or "").lower(), "")


def _is_rate_limit_text(text: Optional[str]) -> bool:
    if not text:
        return False
    lowered = str(text).lower()
    return any(
        tok in lowered
        for tok in ("429", "rate limit", "rate_limit", "usage limit", "tokens per day", "tpd", "quota")
    )


def _dedup_strings(items: List[str], limit: int = 8) -> List[str]:
    seen = set()
    out: List[str] = []
    for raw in items:
        cleaned = clean_text(raw, 220)
        if not cleaned:
            continue
        key = re.sub(r"[^a-z0-9]+", "", cleaned.lower())
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(cleaned)
        if len(out) >= limit:
            break
    return out


class ReportResourceCollector:
    """Collects and deduplicates verified external URLs across all agent outputs."""

    def __init__(self) -> None:
        self._items: Dict[str, ReportResourceItem] = {}
        self._order: List[str] = []

    def add(
        self,
        url: Any,
        *,
        title: Optional[str] = None,
        summary: Optional[str] = None,
        category: Optional[str] = None,
    ) -> None:
        if not _is_valid_http_url(url):
            return
        clean_url = str(url).strip()
        key = _canonical_url(clean_url)
        if not key:
            return
        clean_title = clean_text(title, 120) or _domain_from_url(clean_url) or "External Source"
        clean_summary = clean_text(summary, 200)

        if key in self._items:
            existing = self._items[key]
            if (not existing.title or existing.title == existing.domain) and clean_title:
                existing.title = clean_title
            if not existing.summary and clean_summary:
                existing.summary = clean_summary
            if category and category not in existing.categories:
                existing.categories.append(category)
            return

        self._items[key] = ReportResourceItem(
            title=clean_title,
            url=clean_url,
            domain=_domain_from_url(clean_url),
            summary=clean_summary,
            categories=[category] if category else [],
        )
        self._order.append(key)

    def add_source_list(self, items: Any, category: str) -> None:
        if not isinstance(items, list):
            return
        for item in items:
            if isinstance(item, str):
                self.add(item, category=category)
            elif isinstance(item, dict):
                self.add(
                    item.get("url"),
                    title=item.get("title") or item.get("source"),
                    summary=item.get("content") or item.get("snippet") or item.get("claim"),
                    category=category,
                )

    def build(self, max_items: int = 35) -> List[ReportResourceItem]:
        results: List[ReportResourceItem] = []
        for key in self._order[:max_items]:
            item = self._items[key]
            if not item.summary:
                cats = ", ".join(item.categories) if item.categories else "analysis"
                item.summary = f"Supporting reference used during {cats}."
            results.append(item)
        return results


def _build_idea_overview(extracted: Dict[str, Any]) -> ReportIdeaOverview:
    startup_name = clean_text(
        extracted.get("startup_name") or extracted.get("name") or "Unnamed Startup Idea",
        120,
    )
    industry = clean_text(extracted.get("industry") or "Not specified", 120)
    problem = clean_text(extracted.get("problem") or "Not specified in submitted idea details.", 500)
    solution = clean_text(extracted.get("solution") or "Not specified in submitted idea details.", 500)
    audience = clean_text(
        extracted.get("target_audience") or extracted.get("target_customer") or "Not specified.",
        350,
    )
    summary = clean_text(
        extracted.get("summary") or extracted.get("idea_text") or "No summary available.",
        600,
    )
    value_prop = clean_text(extracted.get("value_proposition"), 300)
    if not value_prop:
        # Keep value proposition concise and distinct from verbatim solution+audience duplication
        value_prop = clean_text(summary, 240) if summary != solution else "See proposed solution above."
    return ReportIdeaOverview(
        startup_name=startup_name,
        industry=industry,
        problem_statement=problem,
        proposed_solution=solution,
        target_audience=audience,
        value_proposition=value_prop,
        business_idea_summary=summary,
    )


def _build_market_and_segmentation(
    mo: Optional[Dict[str, Any]],
    mo_status: Optional[str],
    mo_error: Optional[str],
    resources: ReportResourceCollector,
) -> Tuple[ReportMarketOpportunity, List[ReportSegmentRow], bool, Optional[str], Optional[ReportChartSpec], ReportModuleStatus]:
    if not mo:
        reason = clean_text(mo_error, 200) or "Market opportunity analysis has not been completed for this idea."
        section = ReportMarketOpportunity(
            available=False,
            status="unavailable" if not mo_error else "error",
            unavailable_reason=reason,
            market_size_status="insufficient_data",
            market_size_explanation="Reliable market sizing data is unavailable because Market Opportunity Analysis did not complete.",
        )
        mod = ReportModuleStatus(
            module="Market Opportunity & Segmentation",
            status="error" if mo_error else "unavailable",
            note=reason,
        )
        return section, [], False, reason, None, mod

    overview = mo.get("market_overview") if isinstance(mo.get("market_overview"), dict) else {}
    demand = mo.get("market_demand") if isinstance(mo.get("market_demand"), dict) else {}
    ms = mo.get("market_size") if isinstance(mo.get("market_size"), dict) else {}
    rec_seg = mo.get("recommended_target_segment") if isinstance(mo.get("recommended_target_segment"), dict) else {}
    rec_seg_name = clean_text(rec_seg.get("segment_name"), 120) or None

    # Register market sources with meaningful summaries
    resources.add_source_list(mo.get("sources"), "Market Opportunity")
    for ev in (demand.get("evidence_of_demand") or []):
        if isinstance(ev, dict) and ev.get("source_url"):
            resources.add(
                ev.get("source_url"),
                title=ev.get("source_title"),
                summary=ev.get("claim"),
                category="Market Demand",
            )

    # TAM / SAM / SOM table + chart check
    tier_defs = [
        ("TAM", "Total Addressable Market", "tam"),
        ("SAM", "Serviceable Available Market", "sam"),
        ("SOM", "Serviceable Obtainable Market", "som"),
    ]
    rows: List[ReportMarketSizeRow] = []
    numeric_for_chart: List[Tuple[str, float, str, str, str]] = []
    currencies = set()

    for code, full_label, key in tier_defs:
        metric = ms.get(key) if isinstance(ms.get(key), dict) else None
        if not metric or (metric.get("value") is None and not metric.get("display_value")):
            rows.append(
                ReportMarketSizeRow(
                    tier=code,
                    full_label=full_label,
                    display_value="Insufficient reliable data",
                    evidence_status="Insufficient data",
                    assumptions_or_note=clean_text(
                        metric.get("missing_evidence") if metric else None,
                        200,
                    )
                    or "Insufficient reliable external evidence to quantify this tier.",
                )
            )
            continue

        curr = clean_text(metric.get("currency") or ms.get("currency"), 12) or None
        unit = clean_text(metric.get("unit"), 30) or None
        ev_status = str(metric.get("evidence_status") or "partial")
        est_type = _format_estimation_type(metric.get("estimation_type"))
        display_val = clean_text(metric.get("display_value"), 50)
        if not display_val and metric.get("value") is not None:
            display_val = clean_text(f"{curr or ''} {metric.get('value')} {unit or ''}", 50)

        note_parts = []
        if metric.get("context_note"):
            note_parts.append(clean_text(metric.get("context_note"), 180))
        elif metric.get("assumptions"):
            note_parts.append(clean_text(metric.get("assumptions"), 180))
        if metric.get("formula"):
            note_parts.append(f"Formula: {clean_text(metric.get('formula'), 120)}")

        src_url = metric.get("source_url") if _is_valid_http_url(metric.get("source_url")) else None
        if src_url:
            resources.add(
                src_url,
                title=metric.get("source_title") or f"{code} market sizing source",
                summary=f"Supports {code} ({display_val}).",
                category="TAM / SAM / SOM",
            )
        for ref in (metric.get("input_sources") or []):
            if isinstance(ref, dict) and ref.get("url"):
                resources.add(
                    ref.get("url"),
                    title=ref.get("title"),
                    summary=f"Input source referenced for {code} sizing.",
                    category="TAM / SAM / SOM",
                )

        rows.append(
            ReportMarketSizeRow(
                tier=code,
                full_label=full_label,
                value=float(metric["value"]) if isinstance(metric.get("value"), (int, float)) else None,
                display_value=display_val or "Not quantified",
                unit=unit,
                currency=curr,
                geographic_scope=clean_text(metric.get("geographic_scope"), 60) or None,
                year_or_period=clean_text(metric.get("estimation_period") or metric.get("year"), 40) or None,
                evidence_status=_format_evidence_label(ev_status),
                estimation_type=est_type or None,
                assumptions_or_note=" ".join(note_parts) or None,
                source_url=src_url,
            )
        )

        base_amt = _to_base_amount(metric)
        if base_amt is not None:
            if curr:
                currencies.add(curr.upper())
            numeric_for_chart.append(
                (code, base_amt, display_val, _format_evidence_label(ev_status), curr or "Units")
            )

    ms_chart: Optional[ReportChartSpec] = None
    if len(numeric_for_chart) >= 2 and len(currencies) <= 1:
        chart_curr = next(iter(currencies), "")
        max_amt = max(item[1] for item in numeric_for_chart)
        scale, scale_label = 1.0, chart_curr or "Value"
        if max_amt >= 1_000_000_000:
            scale, scale_label = 1_000_000_000.0, f"{chart_curr} Billions".strip()
        elif max_amt >= 1_000_000:
            scale, scale_label = 1_000_000.0, f"{chart_curr} Millions".strip()
        elif max_amt >= 1_000:
            scale, scale_label = 1_000.0, f"{chart_curr} Thousands".strip()

        has_modeled = any(item[3] == "Modeled estimate" for item in numeric_for_chart)
        palette = {"TAM": "#0F2537", "SAM": "#0F766E", "SOM": "#0284C7"}
        ms_chart = ReportChartSpec(
            chart_id="market_size_comparison",
            title="Market Size Comparison (TAM / SAM / SOM)",
            chart_type="horizontal_bar",
            unit=scale_label,
            legend_note=(
                "Includes modeled estimates where direct published figures were unavailable. Labels indicate evidence basis."
                if has_modeled
                else "All displayed values are backed by retrieved research sources."
            ),
            data=[
                ReportChartDatum(
                    label=f"{code} ({ev_lbl})",
                    value=round(amt / scale, 3),
                    display_value=disp,
                    status_label=ev_lbl,
                    color_hint=palette.get(code, "#0F766E"),
                )
                for code, amt, disp, ev_lbl, _ in numeric_for_chart
            ],
        )

    trends: List[ReportTrendItem] = []
    for t in (mo.get("market_trends") or [])[:6]:
        if not isinstance(t, dict) or not t.get("title"):
            continue
        trends.append(
            ReportTrendItem(
                title=clean_text(t.get("title"), 100),
                category=clean_text(str(t.get("category") or "industry_trend").replace("_", " ").title(), 40),
                description=clean_text(t.get("description"), 220),
                impact=clean_text(str(t.get("impact") or "neutral").title(), 20),
            )
        )

    overview_text = clean_text(
        overview.get("current_market_conditions")
        or overview.get("market_definition")
        or overview.get("target_market_description")
        or "",
        420,
    )
    mo_eff_status = str(mo.get("status") or mo_status or "completed").lower()
    if mo_eff_status not in ("completed", "partial", "insufficient_data"):
        mo_eff_status = "partial"

    section = ReportMarketOpportunity(
        available=True,
        status=mo_eff_status,
        industry_and_overview=overview_text,
        market_category=clean_text(overview.get("market_category"), 120),
        geographic_scope=clean_text(overview.get("geographic_scope"), 80),
        market_demand_summary=clean_text(demand.get("demand_summary"), 360),
        demand_drivers=_dedup_strings(demand.get("demand_drivers") or [], limit=5),
        adoption_barriers=_dedup_strings(demand.get("adoption_barriers") or [], limit=5),
        market_size_status=_format_evidence_label(ms.get("evidence_status")),
        market_size_explanation=clean_text(ms.get("explanation"), 320),
        market_size_rows=rows,
        recommended_segment_name=rec_seg_name,
        recommended_segment_rationale=clean_text(rec_seg.get("rationale"), 280) or None,
        market_trends=trends,
    )

    # Customer Segmentation Table
    seg_rows: List[ReportSegmentRow] = []
    for seg in (mo.get("customer_segments") or [])[:6]:
        if not isinstance(seg, dict) or not seg.get("segment_name"):
            continue
        seg_name = clean_text(seg.get("segment_name"), 100)
        profile = seg.get("customer_profile") if isinstance(seg.get("customer_profile"), dict) else {}
        char_parts = []
        if seg.get("business_model_type"):
            char_parts.append(str(seg.get("business_model_type")))
        if profile.get("demographics"):
            char_parts.append(clean_text(profile.get("demographics"), 90))
        elif seg.get("segment_description"):
            char_parts.append(clean_text(seg.get("segment_description"), 110))
        if profile.get("geography"):
            char_parts.append(clean_text(profile.get("geography"), 50))

        needs_list = _dedup_strings(seg.get("needs") or seg.get("pain_points") or [], limit=3)
        wtp_obj = seg.get("willingness_to_pay") if isinstance(seg.get("willingness_to_pay"), dict) else {}
        wtp_text = clean_text(wtp_obj.get("assessment"), 120) or "Not established"
        attr = clean_text(seg.get("estimated_attractiveness"), 30) or "Not rated"
        is_rec = bool(rec_seg_name and seg_name.lower() == rec_seg_name.lower())

        seg_rows.append(
            ReportSegmentRow(
                segment_name=seg_name,
                characteristics="; ".join(p for p in char_parts if p) or "Not specified",
                customer_needs="; ".join(needs_list) if needs_list else "Not specified",
                potential_demand=f"{attr} attractiveness" if attr != "Not rated" else "Qualitative only",
                willingness_to_pay=wtp_text,
                is_recommended=is_rec,
            )
        )
        resources.add_source_list(seg.get("evidence_sources"), "Customer Segmentation")
        if wtp_obj.get("source_url"):
            resources.add(
                wtp_obj.get("source_url"),
                title=f"WTP evidence ({seg_name})",
                summary=wtp_text,
                category="Customer Segmentation",
            )

    seg_available = len(seg_rows) > 0
    seg_note = None if seg_available else "No customer segments were available from Market Opportunity Analysis."

    mod = ReportModuleStatus(
        module="Market Opportunity & Segmentation",
        status=mo_eff_status,  # type: ignore[arg-type]
        note=(
            f"TAM/SAM/SOM status: {section.market_size_status}; {len(seg_rows)} segments identified."
            if mo_eff_status != "insufficient_data"
            else "Limited external market evidence available."
        ),
    )
    return section, seg_rows, seg_available, seg_note, ms_chart, mod


def _build_competitor_section(
    comp: Optional[Dict[str, Any]],
    comp_status: Optional[str],
    comp_error: Optional[str],
    resources: ReportResourceCollector,
) -> Tuple[ReportCompetitorAnalysis, Optional[ReportChartSpec], ReportModuleStatus]:
    if not comp or comp.get("error"):
        reason = clean_text(comp_error or (comp or {}).get("error"), 200) or "Competitor analysis has not been completed for this idea."
        return (
            ReportCompetitorAnalysis(
                available=False,
                status="error" if comp_error else "unavailable",
                unavailable_reason=reason,
            ),
            None,
            ReportModuleStatus(
                module="Competitor Analysis",
                status="error" if comp_error else "unavailable",
                note=reason,
            ),
        )

    resources.add_source_list(comp.get("sources"), "Competitor Research")

    rows: List[ReportCompetitorRow] = []
    type_counts: Counter[str] = Counter()

    for c in (comp.get("competitors") or [])[:8]:
        if not isinstance(c, dict):
            continue
        name = clean_text(c.get("company") or c.get("name"), 80)
        if not name:
            continue
        comp_type = clean_text(str(c.get("competitor_type") or c.get("category") or "Other").title(), 30)
        type_counts[comp_type] += 1

        products = _dedup_strings(c.get("products") or c.get("key_features") or c.get("features") or [], limit=3)
        product_desc = clean_text(c.get("description"), 140)
        if products and not product_desc:
            product_desc = "; ".join(products)
        elif products:
            product_desc = clean_text(f"{product_desc} ({', '.join(products[:2])})", 170)

        pricing = c.get("pricing") if isinstance(c.get("pricing"), dict) else {}
        pricing_summary = clean_text(pricing.get("pricing_details") or pricing.get("summary"), 110) or None
        if pricing.get("pricing_source_url"):
            resources.add(
                pricing.get("pricing_source_url"),
                title=f"{name} pricing source",
                summary=pricing_summary or f"Pricing reference for {name}.",
                category="Competitor Research",
            )

        urls = []
        raw_urls = c.get("source_urls") or []
        if not raw_urls and isinstance(c.get("evidence_sources"), list):
            raw_urls = [s.get("url") for s in c["evidence_sources"] if isinstance(s, dict) and s.get("url")]
        for u in raw_urls:
            if _is_valid_http_url(u):
                urls.append(str(u).strip())
                resources.add(
                    u,
                    title=f"{name} reference",
                    summary=f"Verifies competitor details for {name}.",
                    category="Competitor Research",
                )

        rows.append(
            ReportCompetitorRow(
                name=name,
                competitor_type=comp_type,
                product_or_service=product_desc or "Not specified",
                target_audience=clean_text(c.get("target_customers"), 100) or "Not specified",
                strengths=_dedup_strings(c.get("strengths") or [], limit=2),
                weaknesses=_dedup_strings(c.get("weaknesses") or [], limit=2),
                pricing_summary=pricing_summary,
                source_urls=list(dict.fromkeys(urls))[:3],
            )
        )

    market_gaps: List[str] = []
    for g in (comp.get("market_gaps") or [])[:5]:
        if isinstance(g, dict) and g.get("gap"):
            gap_text = clean_text(g.get("gap"), 170)
            if gap_text:
                market_gaps.append(gap_text)
            for u in (g.get("source_urls") or []):
                resources.add(u, title="Market gap reference", summary=gap_text, category="Competitor Research")
        elif isinstance(g, str):
            market_gaps.append(clean_text(g, 170))
    if not market_gaps:
        market_gaps = _dedup_strings(comp.get("competitive_gaps") or [], limit=5)

    diff_opps: List[str] = []
    for d in (comp.get("differentiation_opportunities") or [])[:5]:
        if isinstance(d, dict) and d.get("opportunity"):
            diff_opps.append(clean_text(d.get("opportunity"), 170))
        elif isinstance(d, str):
            diff_opps.append(clean_text(d, 170))

    eff_status = str(comp.get("status") or comp_status or ("completed" if rows else "insufficient_data")).lower()
    if eff_status not in ("completed", "partial", "insufficient_data"):
        eff_status = "partial"

    chart: Optional[ReportChartSpec] = None
    if len(rows) >= 2 and type_counts:
        palette = {"Direct": "#0F2537", "Indirect": "#0F766E", "Adjacent": "#0284C7", "Substitute": "#D97706"}
        chart = ReportChartSpec(
            chart_id="competitor_type_distribution",
            title="Discovered Competitors by Type",
            chart_type="pie" if len(type_counts) >= 2 else "bar",
            unit="Competitors",
            legend_note="Counts reflect only competitors verified from retrieved research sources.",
            data=[
                ReportChartDatum(
                    label=ctype,
                    value=float(cnt),
                    display_value=str(cnt),
                    color_hint=palette.get(ctype, "#64748B"),
                )
                for ctype, cnt in type_counts.most_common()
            ],
        )

    section = ReportCompetitorAnalysis(
        available=True,
        status=eff_status,
        competitors=rows,
        market_gaps=_dedup_strings(market_gaps, limit=5),
        differentiation_opportunities=_dedup_strings(diff_opps, limit=5),
    )
    mod = ReportModuleStatus(
        module="Competitor Analysis",
        status=eff_status,  # type: ignore[arg-type]
        note=f"{len(rows)} competitor(s) identified, {len(section.market_gaps)} market gap(s).",
    )
    return section, chart, mod


def _build_swot_and_risks(
    swot: Optional[Dict[str, Any]],
    swot_status: Optional[str],
    swot_error: Optional[str],
    resources: ReportResourceCollector,
) -> Tuple[ReportSwotAnalysis, List[ReportRiskRow], bool, Optional[str], Optional[ReportChartSpec], ReportModuleStatus]:
    safe_error = sanitize_swot_error_message(swot_error)
    is_rate_limited = _is_rate_limit_text(swot_error) or _is_rate_limit_text(safe_error)

    if not swot or swot_status == "error":
        reason = (
            RATE_LIMIT_USER_MESSAGE
            if is_rate_limited
            else (safe_error or "SWOT and Risk Analysis was not available when this report was generated.")
        )
        return (
            ReportSwotAnalysis(
                available=False,
                status="rate_limited" if is_rate_limited else ("error" if swot_error else "unavailable"),
                unavailable_reason=reason,
            ),
            [],
            False,
            reason,
            None,
            ReportModuleStatus(
                module="SWOT & Risk Analysis",
                status="rate_limited" if is_rate_limited else ("error" if swot_error else "unavailable"),
                note=reason,
            ),
        )

    resources.add_source_list(swot.get("sources"), "SWOT & Risk Analysis")

    def _bullets(key: str) -> List[ReportSwotBullet]:
        out: List[ReportSwotBullet] = []
        seen = set()
        for item in (swot.get(key) or [])[:6]:
            if isinstance(item, dict):
                finding = clean_text(item.get("finding"), 160)
                expl = clean_text(item.get("explanation"), 200)
                if not finding:
                    continue
                k = finding.lower()
                if k in seen:
                    continue
                seen.add(k)
                out.append(ReportSwotBullet(text=finding, detail=expl if expl and expl != finding else None))
                resources.add_source_list(item.get("evidence_sources"), "SWOT & Risk Analysis")
            elif isinstance(item, str) and item.strip():
                t = clean_text(item, 180)
                if t.lower() not in seen:
                    seen.add(t.lower())
                    out.append(ReportSwotBullet(text=t))
        return out

    swot_section = ReportSwotAnalysis(
        available=True,
        status=str(swot.get("status") or swot_status or "completed").lower(),
        strengths=_bullets("strengths"),
        weaknesses=_bullets("weaknesses"),
        opportunities=_bullets("opportunities"),
        threats=_bullets("threats"),
        limitations=_dedup_strings(swot.get("limitations") or [], limit=4),
    )

    risk_rows: List[ReportRiskRow] = []
    severity_counts: Counter[str] = Counter()
    for r in (swot.get("risks") or [])[:8]:
        if not isinstance(r, dict):
            continue
        risk_text = clean_text(r.get("risk"), 180)
        if not risk_text:
            continue
        sev = clean_text(r.get("severity"), 20) or None
        if sev in ("High", "Medium", "Low"):
            severity_counts[sev] += 1
        risk_rows.append(
            ReportRiskRow(
                risk=risk_text,
                category=clean_text(str(r.get("category") or "Operational").title(), 30),
                severity=sev,
                likelihood=clean_text(r.get("likelihood"), 20) or None,
                impact=clean_text(r.get("impact"), 20) or None,
                mitigation=clean_text(r.get("mitigation"), 220) or "Not specified in available analysis.",
                source_module="SWOT & Risk Analysis",
            )
        )
        resources.add_source_list(r.get("evidence_sources"), "SWOT & Risk Analysis")

    risk_chart: Optional[ReportChartSpec] = None
    if len(risk_rows) >= 2 and severity_counts:
        order = [("High", "#B91C1C"), ("Medium", "#D97706"), ("Low", "#15803D")]
        risk_chart = ReportChartSpec(
            chart_id="risk_severity_breakdown",
            title="Identified Risks by Severity",
            chart_type="bar",
            unit="Identified Risks",
            legend_note="Based solely on risks returned by the SWOT & Risk Analysis Agent.",
            data=[
                ReportChartDatum(
                    label=lbl,
                    value=float(severity_counts[lbl]),
                    display_value=str(severity_counts[lbl]),
                    color_hint=clr,
                )
                for lbl, clr in order
                if severity_counts.get(lbl, 0) > 0
            ],
        )

    eff_status = swot_section.status
    if eff_status not in ("completed", "partial", "insufficient_data"):
        eff_status = "partial"

    return (
        swot_section,
        risk_rows,
        len(risk_rows) > 0,
        None if risk_rows else "No structured risks were recorded by the SWOT & Risk Analysis Agent.",
        risk_chart,
        ReportModuleStatus(
            module="SWOT & Risk Analysis",
            status=eff_status,  # type: ignore[arg-type]
            note=f"{len(swot_section.strengths) + len(swot_section.weaknesses) + len(swot_section.opportunities) + len(swot_section.threats)} SWOT points, {len(risk_rows)} risks.",
        ),
    )


def _build_mvp_section(
    mvp_raw: Optional[Dict[str, Any]],
) -> Tuple[ReportMvpSection, Optional[ReportChartSpec], ReportModuleStatus]:
    mvp = _unwrap_dict(mvp_raw, "recommendation_result")
    if not mvp or not isinstance(mvp.get("features"), list):
        reason = "MVP Feature Recommendation has not been generated for this idea yet."
        return (
            ReportMvpSection(available=False, status="unavailable", unavailable_reason=reason),
            None,
            ReportModuleStatus(module="MVP Feature Recommendations", status="unavailable", note=reason),
        )

    priority_rank = {"Must-have": 0, "Should-have": 1, "Nice-to-have": 2}
    features: List[ReportMvpFeatureRow] = []
    priority_counts: Counter[str] = Counter()

    for f in mvp.get("features") or []:
        if not isinstance(f, dict) or not f.get("feature_name"):
            continue
        prio = clean_text(f.get("priority"), 30) or "Not specified"
        if prio in priority_rank:
            priority_counts[prio] += 1
        features.append(
            ReportMvpFeatureRow(
                feature=clean_text(f.get("feature_name"), 90),
                purpose=clean_text(f.get("description") or f.get("category"), 170) or "Not specified",
                priority=prio,
                complexity=clean_text(f.get("estimated_complexity"), 20) or None,
                why_it_matters=clean_text(f.get("customer_value") or f.get("reason"), 170) or "Not specified",
            )
        )

    features.sort(key=lambda row: priority_rank.get(row.priority, 9))
    features = features[:10]

    excluded: List[str] = []
    for ex in (mvp.get("excluded_features") or [])[:5]:
        if isinstance(ex, dict):
            nm = clean_text(ex.get("feature_name") or ex.get("feature"), 80)
            rs = clean_text(ex.get("reason"), 100)
            if nm:
                excluded.append(f"{nm}: {rs}" if rs else nm)
        elif isinstance(ex, str) and ex.strip():
            excluded.append(clean_text(ex, 120))

    chart: Optional[ReportChartSpec] = None
    if len(features) >= 2 and priority_counts:
        order = [("Must-have", "#0F766E"), ("Should-have", "#0284C7"), ("Nice-to-have", "#64748B")]
        chart = ReportChartSpec(
            chart_id="mvp_priority_breakdown",
            title="MVP Features by Priority",
            chart_type="pie",
            unit="Features",
            legend_note="Exact count of recommended features grouped by MVP priority tier.",
            data=[
                ReportChartDatum(
                    label=lbl,
                    value=float(priority_counts[lbl]),
                    display_value=str(priority_counts[lbl]),
                    color_hint=clr,
                )
                for lbl, clr in order
                if priority_counts.get(lbl, 0) > 0
            ],
        )

    eff_status = str(mvp.get("status") or "completed").lower()
    if eff_status not in ("completed", "partial"):
        eff_status = "completed"

    return (
        ReportMvpSection(
            available=True,
            status=eff_status,
            mvp_objective=clean_text(mvp.get("mvp_objective"), 260) or None,
            features=features,
            excluded_features=excluded,
        ),
        chart,
        ReportModuleStatus(
            module="MVP Feature Recommendations",
            status=eff_status,  # type: ignore[arg-type]
            note=f"{len(features)} prioritized feature(s) included.",
        ),
    )


def _build_gtm_section(
    gtm_raw: Optional[Dict[str, Any]],
    resources: ReportResourceCollector,
) -> Tuple[ReportGtmSection, ReportModuleStatus]:
    gtm = _unwrap_dict(gtm_raw, "gtm_strategy")
    if not gtm or not (gtm.get("market_positioning") or gtm.get("customer_acquisition_channels")):
        reason = "Go-To-Market Strategy has not been generated for this idea yet."
        return (
            ReportGtmSection(available=False, status="unavailable", unavailable_reason=reason),
            ReportModuleStatus(module="Go-To-Market Strategy", status="unavailable", note=reason),
        )

    resources.add_source_list(gtm.get("sources"), "Go-To-Market Strategy")

    pos = gtm.get("market_positioning") if isinstance(gtm.get("market_positioning"), dict) else {}
    fca = gtm.get("first_customer_acquisition") if isinstance(gtm.get("first_customer_acquisition"), dict) else {}
    mkt = gtm.get("marketing_strategy") if isinstance(gtm.get("marketing_strategy"), dict) else {}
    roadmap = gtm.get("launch_roadmap") if isinstance(gtm.get("launch_roadmap"), dict) else {}

    channels: List[ReportGtmChannelRow] = []
    for ch in (gtm.get("customer_acquisition_channels") or [])[:6]:
        if not isinstance(ch, dict) or not ch.get("channel"):
            continue
        channels.append(
            ReportGtmChannelRow(
                channel=clean_text(ch.get("channel"), 70),
                target_audience=clean_text(ch.get("target_audience"), 90) or "Target segment",
                approach=clean_text(ch.get("implementation_approach") or ch.get("suitability_reason"), 160) or "Not specified",
                priority=clean_text(ch.get("priority"), 20) or None,
                cost_level=clean_text(ch.get("cost_level"), 20) or None,
                success_metric=clean_text(ch.get("success_metric"), 90) or None,
            )
        )

    phases: List[ReportGtmPhase] = []
    for key, fallback_label in (("pre_launch", "Pre-Launch"), ("launch", "Launch"), ("post_launch", "Post-Launch")):
        pdata = roadmap.get(key)
        if not isinstance(pdata, dict):
            continue
        objs = _dedup_strings(pdata.get("objectives") or pdata.get("activities") or [], limit=3)
        if not objs and not pdata.get("timeline"):
            continue
        phases.append(
            ReportGtmPhase(
                phase=clean_text(pdata.get("phase_label") or fallback_label, 50),
                timeline=clean_text(pdata.get("timeline"), 40) or "TBD",
                objectives=objs,
            )
        )

    early_acq = _dedup_strings(
        [
            *(fca.get("where_and_how_to_reach") or []),
            fca.get("initial_validation_approach") or "",
        ],
        limit=4,
    )
    recs = _dedup_strings(
        [
            *(mkt.get("marketing_priorities") or []),
            mkt.get("initial_launch_campaign") or "",
        ],
        limit=4,
    )

    eff_status = str(gtm.get("status") or "completed").lower()
    if eff_status not in ("completed", "partial"):
        eff_status = "completed"

    return (
        ReportGtmSection(
            available=True,
            status=eff_status,
            market_positioning=clean_text(pos.get("positioning_statement") or pos.get("product_positioning"), 300),
            unique_value_proposition=clean_text(pos.get("unique_value_proposition"), 220),
            target_customers=clean_text(fca.get("recommended_initial_segment") or fca.get("ideal_early_adopter_profile"), 200),
            early_customer_acquisition=early_acq,
            channels=channels,
            launch_phases=phases,
            recommendations=recs,
        ),
        ReportModuleStatus(
            module="Go-To-Market Strategy",
            status=eff_status,  # type: ignore[arg-type]
            note=f"{len(channels)} channel(s), {len(phases)} launch phase(s).",
        ),
    )


def generate_validation_report(
    *,
    extracted_details: Optional[Dict[str, Any]],
    market_opportunity: Optional[Any] = None,
    market_opportunity_status: Optional[str] = None,
    market_opportunity_error: Optional[str] = None,
    competitor_analysis: Optional[Any] = None,
    competitor_analysis_status: Optional[str] = None,
    competitor_analysis_error: Optional[str] = None,
    swot_risk_analysis: Optional[Any] = None,
    swot_risk_analysis_status: Optional[str] = None,
    swot_risk_analysis_error: Optional[str] = None,
    mvp_recommendation: Optional[Any] = None,
    gtm_strategy: Optional[Any] = None,
    web_search_results: Optional[List[Dict[str, Any]]] = None,
) -> StructuredValidationReport:
    """
    Build a complete StructuredValidationReport purely from existing agent outputs.
    Zero LLM or web-search calls are performed here.
    """
    if not isinstance(extracted_details, dict) or not any(
        clean_text(extracted_details.get(k))
        for k in ("startup_name", "problem", "solution", "summary", "idea_text")
    ):
        raise InvalidReportInputError(
            "Startup idea details are required before generating a validation report."
        )

    resources = ReportResourceCollector()
    idea_overview = _build_idea_overview(extracted_details)

    mo_dict = market_opportunity if isinstance(market_opportunity, dict) else (
        market_opportunity.model_dump(mode="json") if hasattr(market_opportunity, "model_dump") else None
    )
    comp_dict = competitor_analysis if isinstance(competitor_analysis, dict) else (
        competitor_analysis.model_dump(mode="json") if hasattr(competitor_analysis, "model_dump") else None
    )
    swot_dict = swot_risk_analysis if isinstance(swot_risk_analysis, dict) else (
        swot_risk_analysis.model_dump(mode="json") if hasattr(swot_risk_analysis, "model_dump") else None
    )

    mo_sec, seg_rows, seg_avail, seg_note, ms_chart, mo_mod = _build_market_and_segmentation(
        mo_dict, market_opportunity_status, market_opportunity_error, resources
    )
    comp_sec, comp_chart, comp_mod = _build_competitor_section(
        comp_dict, competitor_analysis_status, competitor_analysis_error, resources
    )
    swot_sec, risk_rows, risk_avail, risk_note, risk_chart, swot_mod = _build_swot_and_risks(
        swot_dict, swot_risk_analysis_status, swot_risk_analysis_error, resources
    )
    mvp_sec, mvp_chart, mvp_mod = _build_mvp_section(mvp_recommendation)
    gtm_sec, gtm_mod = _build_gtm_section(gtm_strategy, resources)

    # Add initial Tavily discovery sources last so richer contextual descriptions win deduplication
    resources.add_source_list(web_search_results, "Initial Web Discovery")

    charts = [c for c in (ms_chart, comp_chart, risk_chart, mvp_chart) if c is not None]
    module_statuses = [mo_mod, comp_mod, swot_mod, mvp_mod, gtm_mod]
    unavailable_sections = [
        m.module for m in module_statuses if m.status in ("unavailable", "error", "rate_limited")
    ]

    # Executive Summary synthesis (strictly derived, non-repetitive)
    tam_row = next((r for r in mo_sec.market_size_rows if r.tier == "TAM"), None)
    main_opp = (
        f"TAM: {tam_row.display_value} ({tam_row.evidence_status})."
        if tam_row and tam_row.value is not None
        else (mo_sec.market_demand_summary or "Market sizing requires additional reliable evidence.")
    )
    target_customers = mo_sec.recommended_segment_name or idea_overview.target_audience

    key_findings: List[str] = []
    if mo_sec.recommended_segment_name:
        key_findings.append(f"Recommended initial target segment: {mo_sec.recommended_segment_name}.")
    if comp_sec.available and comp_sec.competitors:
        key_findings.append(
            f"{len(comp_sec.competitors)} relevant competitor(s) mapped across the landscape."
        )
    if comp_sec.market_gaps:
        key_findings.append(f"Key market gap: {comp_sec.market_gaps[0]}")
    if mvp_sec.available and mvp_sec.features:
        must_haves = sum(1 for f in mvp_sec.features if f.priority == "Must-have")
        key_findings.append(f"MVP roadmap includes {len(mvp_sec.features)} features ({must_haves} Must-have).")
    if gtm_sec.available and gtm_sec.channels:
        key_findings.append(f"Top GTM channel identified: {gtm_sec.channels[0].channel}.")

    important_concerns: List[str] = []
    if mo_sec.adoption_barriers:
        important_concerns.append(mo_sec.adoption_barriers[0])
    if risk_rows:
        high_risk = next((r for r in risk_rows if r.severity == "High"), risk_rows[0])
        important_concerns.append(f"Risk: {high_risk.risk}")
    for mod in module_statuses:
        if mod.status == "rate_limited":
            important_concerns.append(f"{mod.module} was skipped due to temporary AI usage limits.")
        elif mod.status in ("error", "unavailable"):
            important_concerns.append(f"{mod.module} is not yet available in this report.")

    exec_summary = ReportExecutiveSummary(
        startup_name=idea_overview.startup_name,
        short_description=clean_text(idea_overview.business_idea_summary, 260),
        problem=clean_text(idea_overview.problem_statement, 240),
        solution=clean_text(idea_overview.proposed_solution, 240),
        target_customers=clean_text(target_customers, 200),
        main_market_opportunity=clean_text(main_opp, 220),
        key_findings=_dedup_strings(key_findings, limit=5),
        important_concerns=_dedup_strings(important_concerns, limit=5),
    )

    # Final Assessment (grounded, non-promissory)
    main_opportunities = _dedup_strings(
        [
            *[b.text for b in swot_sec.opportunities[:2]],
            *comp_sec.differentiation_opportunities[:2],
            *mo_sec.demand_drivers[:2],
        ],
        limit=4,
    )
    main_challenges = _dedup_strings(
        [
            *[b.text for b in swot_sec.weaknesses[:2]],
            *mo_sec.adoption_barriers[:2],
            *[b.text for b in swot_sec.threats[:1]],
        ],
        limit=4,
    )
    important_risks = _dedup_strings(
        [f"{r.risk} ({r.severity} severity)" if r.severity else r.risk for r in risk_rows[:4]],
        limit=4,
    )

    next_steps: List[str] = []
    if mo_sec.recommended_segment_name:
        next_steps.append(f"Validate problem-solution fit directly with '{mo_sec.recommended_segment_name}' early adopters.")
    if mvp_sec.available and mvp_sec.features:
        must_names = [f.feature for f in mvp_sec.features if f.priority == "Must-have"][:2]
        if must_names:
            next_steps.append(f"Build and test core Must-have MVP features first: {', '.join(must_names)}.")
    if gtm_sec.available and gtm_sec.channels:
        next_steps.append(f"Run a focused pilot campaign via {gtm_sec.channels[0].channel} and measure conversion.")
    if any(r.evidence_status == "Modeled estimate" for r in mo_sec.market_size_rows):
        next_steps.append("Replace modeled TAM/SAM/SOM assumptions with primary customer willingness-to-pay research.")
    if unavailable_sections:
        next_steps.append(f"Complete missing analysis modules when available: {', '.join(unavailable_sections)}.")

    final_assessment = ReportFinalAssessment(
        main_opportunities=main_opportunities or ["Insufficient completed opportunity data to summarize."],
        main_challenges=main_challenges or ["No specific market or execution challenges recorded yet."],
        important_risks=important_risks or (
            [risk_note] if risk_note else ["No structured risks recorded from available modules."]
        ),
        recommended_next_steps=_dedup_strings(next_steps, limit=5) or ["Complete missing validation analyses and interview target customers."],
    )

    overall_status = "completed" if not unavailable_sections else "partial"

    return StructuredValidationReport(
        report_title=f"Startup Validation Report: {idea_overview.startup_name}",
        startup_name=idea_overview.startup_name,
        industry=idea_overview.industry,
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        status=overall_status,  # type: ignore[arg-type]
        module_statuses=module_statuses,
        unavailable_sections=unavailable_sections,
        executive_summary=exec_summary,
        idea_overview=idea_overview,
        market_opportunity=mo_sec,
        customer_segmentation=seg_rows,
        segmentation_available=seg_avail,
        segmentation_note=seg_note,
        competitor_analysis=comp_sec,
        swot_analysis=swot_sec,
        risk_analysis=risk_rows,
        risk_available=risk_avail,
        risk_note=risk_note,
        mvp_recommendations=mvp_sec,
        go_to_market=gtm_sec,
        final_assessment=final_assessment,
        research_resources=resources.build(max_items=35),
        charts=charts,
    )
