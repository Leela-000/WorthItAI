from typing import List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class IdeaCreate(BaseModel):
    idea_text: str


class IdeaResponse(BaseModel):
    id: int
    idea_text: str

    model_config = ConfigDict(from_attributes=True)


# ---------------------------------------------------------------------------
# Milestone 2: Market Opportunity & Customer Segmentation Shared Contracts
# Designed to remain independent from Competitor Discovery & Comparison Agent
# while enabling clean sequential orchestration.
# ---------------------------------------------------------------------------

class ExtractedIdeaInput(BaseModel):
    """Normalized extracted startup idea passed into Milestone 2 agents."""

    startup_name: Optional[str] = None
    industry: Optional[str] = None
    problem: Optional[str] = None
    solution: Optional[str] = None
    target_audience: Optional[str] = None
    summary: Optional[str] = None
    idea_text: Optional[str] = None


class ResearchSource(BaseModel):
    title: Optional[str] = None
    url: Optional[str] = None
    content: Optional[str] = None
    score: Optional[float] = None


class MarketOverview(BaseModel):
    summary: str = ""
    industry: Optional[str] = None
    market_stage: Optional[str] = None


class MarketDemand(BaseModel):
    demand_level: Optional[str] = None
    evidence: List[str] = Field(default_factory=list)


class MarketSize(BaseModel):
    estimate: Optional[str] = None
    currency: Optional[str] = None
    year: Optional[str] = None
    source: Optional[str] = None


class MarketMetricEstimate(BaseModel):
    metric: str
    estimate: Optional[str] = None
    confidence: Optional[str] = None
    source_urls: List[str] = Field(default_factory=list)


class MarketOpportunityResult(BaseModel):
    status: Literal["completed", "partial", "insufficient_data"] = "completed"
    market_overview: MarketOverview = Field(default_factory=MarketOverview)
    market_demand: MarketDemand = Field(default_factory=MarketDemand)
    market_size: MarketSize = Field(default_factory=MarketSize)
    trends: List[str] = Field(default_factory=list)
    customer_segments: List[str] = Field(default_factory=list)
    recommended_target_segment: Optional[str] = None
    market_opportunities: List[str] = Field(default_factory=list)
    market_barriers: List[str] = Field(default_factory=list)
    market_entry_assessment: Optional[str] = None
    recommendations: List[str] = Field(default_factory=list)
    sources: List[ResearchSource] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    research_queries_used: List[str] = Field(default_factory=list)


class MarketOpportunityRequest(BaseModel):
    idea_id: Optional[int] = None
    extracted_details: ExtractedIdeaInput
    existing_web_results: Optional[List[dict]] = None


class MarketOpportunityResponse(BaseModel):
    message: str
    idea_id: Optional[int] = None
    status: Literal["completed", "partial", "insufficient_data", "error"]
    market_opportunity_status: Optional[str] = None
    market_opportunity: Optional[MarketOpportunityResult] = None
    error: Optional[str] = None