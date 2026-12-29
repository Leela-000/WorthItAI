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
    """Preserved external web research source retrieved via Tavily."""

    title: str
    url: str
    content: str
    source: Optional[str] = None
    published_date: Optional[str] = None
    query: Optional[str] = None
    credibility_tier: Optional[str] = None


class MarketOverview(BaseModel):
    industry: str = "Not determined"
    market_category: str = "Not determined"
    market_definition: Optional[str] = None
    geographic_scope: str = "Not specified"
    target_market_description: Optional[str] = None
    current_market_conditions: str = ""
    relevant_trends_summary: str = ""
    supporting_sources: List[str] = Field(default_factory=list)


class DemandEvidenceItem(BaseModel):
    claim: str
    source_title: Optional[str] = None
    source_url: Optional[str] = None


class MarketDemand(BaseModel):
    evidence_of_demand: List[DemandEvidenceItem] = Field(default_factory=list)
    existing_customer_problems: List[str] = Field(default_factory=list)
    demand_drivers: List[str] = Field(default_factory=list)
    customer_behaviour_insights: List[str] = Field(default_factory=list)
    adoption_barriers: List[str] = Field(default_factory=list)
    emerging_opportunities: List[str] = Field(default_factory=list)
    demand_summary: str = ""
    demand_limitations: Optional[str] = None


class SourceReference(BaseModel):
    title: Optional[str] = None
    url: str


class MarketMetricEstimate(BaseModel):
    """Single TAM / SAM / SOM figure (source-backed, calculated, or transparently estimated)."""

    value: Optional[float] = None
    display_value: Optional[str] = None
    unit: Optional[str] = None
    currency: Optional[str] = None
    year: Optional[str] = None
    geographic_scope: Optional[str] = None
    estimation_type: Optional[Literal["directly_reported", "calculated", "estimated"]] = None
    estimation_period: Optional[str] = None
    formula: Optional[str] = None
    source_title: Optional[str] = None
    source_url: Optional[str] = None
    source_date: Optional[str] = None
    assumptions: Optional[str] = None
    context_note: Optional[str] = None
    input_sources: List[SourceReference] = Field(default_factory=list)
    missing_evidence: Optional[str] = None
    evidence_status: Literal[
        "supported", "partial", "estimated", "insufficient_data"
    ] = "insufficient_data"


class MarketSize(BaseModel):
    tam: Optional[MarketMetricEstimate] = None
    sam: Optional[MarketMetricEstimate] = None
    som: Optional[MarketMetricEstimate] = None
    currency: Optional[str] = None
    methodology: Optional[str] = None
    evidence_status: Literal[
        "supported", "partial", "estimated", "insufficient_data"
    ] = "insufficient_data"
    explanation: str = "Insufficient reliable data to quantify TAM, SAM, or SOM."
    missing_evidence: List[str] = Field(default_factory=list)


class MarketTrend(BaseModel):
    title: str
    category: Literal[
        "industry_trend",
        "growth_indicator",
        "technology_change",
        "consumer_behaviour",
        "new_entrant_opportunity",
    ] = "industry_trend"
    description: str
    why_it_matters: Optional[str] = None
    supporting_evidence: Optional[str] = None
    year: Optional[str] = None
    impact: Literal["positive", "negative", "mixed", "neutral"] = "neutral"
    supporting_sources: List[str] = Field(default_factory=list)


class CustomerProfile(BaseModel):
    demographics: Optional[str] = None
    geography: Optional[str] = None
    psychographics: Optional[str] = None
    behaviours: Optional[str] = None
    industry_and_org_size: Optional[str] = None


class WillingnessToPay(BaseModel):
    assessment: str = "Insufficient reliable pricing or willingness-to-pay evidence."
    evidence_status: Literal[
        "supported", "partial", "insufficient_data"
    ] = "insufficient_data"
    source_url: Optional[str] = None


class CustomerSegment(BaseModel):
    segment_name: str
    business_model_type: Literal["B2B", "B2C", "B2B2C", "Mixed"] = "Mixed"
    segment_description: str
    customer_profile: CustomerProfile = Field(default_factory=CustomerProfile)
    needs: List[str] = Field(default_factory=list)
    pain_points: List[str] = Field(default_factory=list)
    existing_alternatives: List[str] = Field(default_factory=list)
    buying_motivations: List[str] = Field(default_factory=list)
    willingness_to_pay: WillingnessToPay = Field(default_factory=WillingnessToPay)
    estimated_attractiveness: Literal["High", "Medium", "Low"] = "Medium"
    attractiveness_explanation: str = ""
    accessibility: Optional[str] = None
    competition_level: Optional[str] = None
    recommended_priority: Optional[str] = None
    evidence_status: Literal[
        "supported", "partial", "insufficient_data"
    ] = "partial"
    validation_required: bool = True
    evidence_sources: List[SourceReference] = Field(default_factory=list)


class RecommendedTargetSegment(BaseModel):
    segment_name: str = ""
    rationale: str = ""
    key_advantages: List[str] = Field(default_factory=list)
    initial_go_to_market_focus: str = ""
    evidence_sources: List[SourceReference] = Field(default_factory=list)


class MarketEntryFactor(BaseModel):
    title: str
    description: str
    relevance_to_startup: Optional[str] = None
    evidence: Optional[str] = None
    validation_status: Optional[str] = None
    category: Optional[str] = None
    level: Literal["High", "Medium", "Low"] = "Medium"
    regulatory_concern: bool = False
    supporting_sources: List[str] = Field(default_factory=list)


class MarketEntryAssessment(BaseModel):
    regulatory_concerns: List[str] = Field(default_factory=list)
    market_uncertainties: List[str] = Field(default_factory=list)
    recommended_entry_approach: str = ""


class MarketRecommendation(BaseModel):
    title: str
    category: Optional[str] = None
    action: str
    rationale: str
    expected_benefit: Optional[str] = None
    supporting_evidence: Optional[str] = None
    supporting_sources: List[str] = Field(default_factory=list)
    priority: Literal["High", "Medium", "Low"] = "Medium"


class MarketOpportunityResult(BaseModel):
    """Structured output contract for Market Opportunity & Customer Segmentation Agent."""

    status: Literal[
        "completed", "partial", "insufficient_data"
    ] = "completed"
    market_overview: MarketOverview = Field(default_factory=MarketOverview)
    market_demand: MarketDemand = Field(default_factory=MarketDemand)
    market_size: MarketSize = Field(default_factory=MarketSize)
    market_trends: List[MarketTrend] = Field(default_factory=list)
    customer_segments: List[CustomerSegment] = Field(default_factory=list)
    recommended_target_segment: Optional[RecommendedTargetSegment] = None
    market_opportunities: List[MarketEntryFactor] = Field(default_factory=list)
    market_barriers: List[MarketEntryFactor] = Field(default_factory=list)
    market_entry_assessment: MarketEntryAssessment = Field(
        default_factory=MarketEntryAssessment
    )
    recommendations: List[MarketRecommendation] = Field(default_factory=list)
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
    status: Optional[
        Literal["completed", "partial", "insufficient_data", "error"]
    ] = None
    market_opportunity_status: Optional[
        Literal["completed", "partial", "insufficient_data", "error"]
    ] = None
    market_opportunity: Optional[MarketOpportunityResult] = None
    error: Optional[str] = None




# ---------------------------------------------------------------------------
# Competitor Discovery & Comparison Agent
# Independent of Market Opportunity schemas. Optional segment context is
# accepted so the two agents can run sequentially without sharing internals.
# ---------------------------------------------------------------------------

class CompetitorPricing(BaseModel):
    """Pricing statement kept only when a retrieved source supports it."""
    summary: str = "Insufficient reliable pricing evidence in retrieved sources."
    evidence_status: Literal["supported", "partial", "insufficient_data"] = "insufficient_data"
    source_url: Optional[str] = None


class CompetitorProfile(BaseModel):
    name: str
    website: Optional[str] = None
    category: Literal["direct", "indirect", "substitute"] = "direct"
    description: str
    target_customers: str = ""
    key_features: List[str] = Field(default_factory=list)
    pricing: CompetitorPricing = Field(default_factory=CompetitorPricing)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    differentiation_vs_idea: str = ""
    evidence_sources: List[SourceReference] = Field(default_factory=list)


class ComparisonCell(BaseModel):
    competitor_name: str
    value: str


class ComparisonRow(BaseModel):
    dimension: str
    cells: List[ComparisonCell] = Field(default_factory=list)


class CompetitorRecommendation(BaseModel):
    title: str
    action: str
    priority: Literal["High", "Medium", "Low"] = "Medium"


class CompetitorAnalysisResult(BaseModel):
    """Structured output contract for the Competitor Discovery & Comparison Agent."""
    status: Literal["completed", "partial", "insufficient_data"] = "completed"
    competitors: List[CompetitorProfile] = Field(default_factory=list)
    comparison_dimensions: List[str] = Field(default_factory=list)
    comparison_rows: List[ComparisonRow] = Field(default_factory=list)
    competitive_gaps: List[str] = Field(default_factory=list)
    threats: List[str] = Field(default_factory=list)
    recommendations: List[CompetitorRecommendation] = Field(default_factory=list)
    sources: List[ResearchSource] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    research_queries_used: List[str] = Field(default_factory=list)


class CompetitorAnalysisRequest(BaseModel):
    idea_id: Optional[int] = None
    extracted_details: ExtractedIdeaInput
    customer_segments: Optional[List[CustomerSegment]] = None
    recommended_target_segment: Optional[RecommendedTargetSegment] = None
    existing_sources: Optional[List[dict]] = None
    existing_web_results: Optional[List[dict]] = None


class CompetitorAnalysisResponse(BaseModel):
    message: str
    idea_id: Optional[int] = None
    competitor_analysis_status: Literal["completed", "partial", "insufficient_data", "error"]
    competitor_analysis: Optional[CompetitorAnalysisResult] = None
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# SWOT & Risk Analysis Agent
# Independent of the Market Opportunity and Competitor Analysis schemas.
# Those results are accepted as upstream context; they are not redefined here.
# ---------------------------------------------------------------------------

class SwotFinding(BaseModel):
    """One grounded SWOT statement."""
    finding: str
    explanation: str
    evidence_sources: List[SourceReference] = Field(default_factory=list)


class SwotRisk(BaseModel):
    """One grounded risk and a mitigation that does not introduce new facts."""
    risk: str
    category: Literal[
        "market",
        "competitive",
        "financial",
        "operational",
        "technical",
        "regulatory",
        "execution",
    ] = "operational"
    likelihood: Literal["High", "Medium", "Low"] = "Medium"
    impact: Literal["High", "Medium", "Low"] = "Medium"
    severity: Literal["High", "Medium", "Low"] = "Medium"
    mitigation: str = "No source-backed mitigation was identified."
    evidence_sources: List[SourceReference] = Field(default_factory=list)


class SwotRecommendation(BaseModel):
    title: str
    action: str
    priority: Literal["High", "Medium", "Low"] = "Medium"


class SwotRiskAnalysisResult(BaseModel):
    """Structured output contract for the SWOT & Risk Analysis Agent."""
    status: Literal["completed", "partial", "insufficient_data"] = "completed"
    strengths: List[SwotFinding] = Field(default_factory=list)
    weaknesses: List[SwotFinding] = Field(default_factory=list)
    opportunities: List[SwotFinding] = Field(default_factory=list)
    threats: List[SwotFinding] = Field(default_factory=list)
    risks: List[SwotRisk] = Field(default_factory=list)
    recommendations: List[SwotRecommendation] = Field(default_factory=list)
    sources: List[ResearchSource] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class SwotRiskAnalysisRequest(BaseModel):
    idea_id: Optional[int] = None
    extracted_details: ExtractedIdeaInput
    market_opportunity: Optional[MarketOpportunityResult] = None
    competitor_analysis: Optional[CompetitorAnalysisResult] = None
    existing_sources: Optional[List[dict]] = None
    existing_web_results: Optional[List[dict]] = None


class SwotRiskAnalysisResponse(BaseModel):
    message: str
    idea_id: Optional[int] = None
    swot_risk_analysis_status: Literal["completed", "partial", "insufficient_data", "error"]
    swot_risk_analysis: Optional[SwotRiskAnalysisResult] = None
    error: Optional[str] = None



# ---------------------------------------------------------------------------
# Conversational Advisor Schemas
# ---------------------------------------------------------------------------

class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)


class ConversationRequest(BaseModel):
    """Conversation request. Research is optional and future-agent friendly."""
    question: str = Field(min_length=1, max_length=4000)
    idea_id: Optional[int] = None
    user_id: Optional[str] = Field(default=None, max_length=200)
    session_id: Optional[str] = Field(default=None, max_length=200)
    startup_idea: Optional[dict] = None
    research_context: Optional[dict] = None
    conversation_history: Optional[List[ConversationMessage]] = None


class ConversationReference(BaseModel):
    title: str
    url: str


class ConversationResponse(BaseModel):
    agent: Literal["Conversational Advisor"]
    status: Literal["success"]
    answer: str
    session_id: str
    unavailable_research: List[str] = Field(default_factory=list)
    references: List[ConversationReference] = Field(default_factory=list)
