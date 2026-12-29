# Milestone 2 Agent Interface Contract

This document defines the input/output contract for the **Market Opportunity and Customer Segmentation Agent** (`backend/agents/market_opportunity.py`) so it can run independently or be composed in a sequential pipeline alongside the **Competitor Discovery and Comparison Agent**.

## 1. Independent Function Entry Point

```python
from agents.market_opportunity import analyze_market_opportunity

result: MarketOpportunityResult = analyze_market_opportunity(
    extracted_details=extracted_details,     # dict or ExtractedIdeaInput
    existing_web_results=web_results,        # optional list of Tavily result dicts
)
```

## 2. Shared Input Contract (`ExtractedIdeaInput` in `backend/schemas.py`)

```json
{
  "startup_name": "string | null",
  "industry": "string | null",
  "problem": "string | null",
  "solution": "string | null",
  "target_audience": "string | null",
  "summary": "string | null",
  "idea_text": "string | null"
}
```

## 3. Output Contract (`MarketOpportunityResult` in `backend/schemas.py`)

```json
{
  "status": "completed | partial | insufficient_data",
  "market_overview": {
    "industry": "string",
    "market_category": "string",
    "geographic_scope": "string",
    "current_market_conditions": "string",
    "relevant_trends_summary": "string",
    "supporting_sources": ["url"]
  },
  "market_demand": {
    "evidence_of_demand": [{ "claim": "string", "source_title": "string", "source_url": "url" }],
    "existing_customer_problems": ["string"],
    "demand_drivers": ["string"],
    "adoption_barriers": ["string"],
    "emerging_opportunities": ["string"],
    "demand_summary": "string"
  },
  "market_size": {
    "tam": { "value": 0.0, "display_value": "string", "unit": "string", "currency": "string", "year": "string", "geographic_scope": "string", "estimation_type": "directly_reported | calculated | estimated | null", "estimation_period": "string | null", "formula": "string | null", "source_title": "string", "source_url": "url | null", "source_date": "string", "assumptions": "string", "context_note": "string | null", "input_sources": [{ "title": "string", "url": "url" }], "missing_evidence": "string | null", "evidence_status": "supported | partial | estimated | insufficient_data" },
    "sam": null,
    "som": null,
    "currency": "string | null",
    "methodology": "string | null",
    "evidence_status": "supported | partial | estimated | insufficient_data",
    "explanation": "string",
    "missing_evidence": ["string"]
  },
  "market_trends": [],
  "customer_segments": [],
  "recommended_target_segment": {},
  "market_opportunities": [],
  "market_barriers": [],
  "market_entry_assessment": {
    "regulatory_concerns": ["string"],
    "market_uncertainties": ["string"],
    "recommended_entry_approach": "string"
  },
  "recommendations": [],
  "sources": [{ "title": "string", "url": "url", "content": "string", "source": "string", "published_date": "string | null", "query": "string | null", "credibility_tier": "string | null" }],
  "limitations": ["string"],
  "research_queries_used": ["string"]
}
```

## 4. Sequential Orchestration Handoff to Competitor Discovery Agent

When both Milestone 2 agents are orchestrated sequentially:
1. Pass `extracted_details` and `web_search_results` into `analyze_market_opportunity(...)`.
2. Pass `extracted_details`, `market_opportunity.customer_segments`, `market_opportunity.recommended_target_segment`, and `market_opportunity.sources` (to avoid duplicate Tavily queries) as optional context to the Competitor Discovery agent.
3. Combine both outputs at the route/orchestrator level under separate top-level response keys:
   - `"market_opportunity"`: `MarketOpportunityResult`
   - `"competitor_analysis"`: teammate's schema (independent)
