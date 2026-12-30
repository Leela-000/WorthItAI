from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ReportModuleStatus(BaseModel):
    module: str
    status: Literal["completed", "partial", "insufficient_data", "unavailable", "rate_limited", "error"]
    note: Optional[str] = None


class ReportResourceItem(BaseModel):
    title: str
    url: str
    domain: Optional[str] = None
    summary: str = ""
    categories: List[str] = Field(default_factory=list)


class ReportChartDatum(BaseModel):
    label: str
    value: float
    display_value: str
    status_label: Optional[str] = None
    color_hint: Optional[str] = None


class ReportChartSpec(BaseModel):
    chart_id: str
    title: str
    chart_type: Literal["horizontal_bar", "bar", "pie"]
    unit: str
    legend_note: Optional[str] = None
    data: List[ReportChartDatum] = Field(default_factory=list)


class ReportExecutiveSummary(BaseModel):
    startup_name: str
    short_description: str
    problem: str
    solution: str
    target_customers: str
    main_market_opportunity: str
    key_findings: List[str] = Field(default_factory=list)
    important_concerns: List[str] = Field(default_factory=list)


class ReportIdeaOverview(BaseModel):
    startup_name: str
    industry: str
    problem_statement: str
    proposed_solution: str
    target_audience: str
    value_proposition: str
    business_idea_summary: str


class ReportMarketSizeRow(BaseModel):
    tier: str
    full_label: str
    value: Optional[float] = None
    display_value: str
    unit: Optional[str] = None
    currency: Optional[str] = None
    geographic_scope: Optional[str] = None
    year_or_period: Optional[str] = None
    evidence_status: str
    estimation_type: Optional[str] = None
    assumptions_or_note: Optional[str] = None
    source_url: Optional[str] = None


class ReportTrendItem(BaseModel):
    title: str
    category: str
    description: str
    impact: str


class ReportMarketOpportunity(BaseModel):
    available: bool = False
    status: str = "unavailable"
    unavailable_reason: Optional[str] = None
    industry_and_overview: str = ""
    market_category: str = ""
    geographic_scope: str = ""
    market_demand_summary: str = ""
    demand_drivers: List[str] = Field(default_factory=list)
    adoption_barriers: List[str] = Field(default_factory=list)
    market_size_status: str = "insufficient_data"
    market_size_explanation: str = ""
    market_size_rows: List[ReportMarketSizeRow] = Field(default_factory=list)
    recommended_segment_name: Optional[str] = None
    recommended_segment_rationale: Optional[str] = None
    market_trends: List[ReportTrendItem] = Field(default_factory=list)


class ReportSegmentRow(BaseModel):
    segment_name: str
    characteristics: str
    customer_needs: str
    potential_demand: str
    willingness_to_pay: str
    is_recommended: bool = False


class ReportCompetitorRow(BaseModel):
    name: str
    competitor_type: str
    product_or_service: str
    target_audience: str
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    pricing_summary: Optional[str] = None
    source_urls: List[str] = Field(default_factory=list)


class ReportCompetitorAnalysis(BaseModel):
    available: bool = False
    status: str = "unavailable"
    unavailable_reason: Optional[str] = None
    competitors: List[ReportCompetitorRow] = Field(default_factory=list)
    market_gaps: List[str] = Field(default_factory=list)
    differentiation_opportunities: List[str] = Field(default_factory=list)


class ReportSwotBullet(BaseModel):
    text: str
    detail: Optional[str] = None


class ReportSwotAnalysis(BaseModel):
    available: bool = False
    status: str = "unavailable"
    unavailable_reason: Optional[str] = None
    strengths: List[ReportSwotBullet] = Field(default_factory=list)
    weaknesses: List[ReportSwotBullet] = Field(default_factory=list)
    opportunities: List[ReportSwotBullet] = Field(default_factory=list)
    threats: List[ReportSwotBullet] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)


class ReportRiskRow(BaseModel):
    risk: str
    category: str
    severity: Optional[str] = None
    likelihood: Optional[str] = None
    impact: Optional[str] = None
    mitigation: str = "Not specified in available analysis."
    source_module: str = "SWOT & Risk Analysis"


class ReportMvpFeatureRow(BaseModel):
    feature: str
    purpose: str
    priority: str
    complexity: Optional[str] = None
    why_it_matters: str


class ReportMvpSection(BaseModel):
    available: bool = False
    status: str = "unavailable"
    unavailable_reason: Optional[str] = None
    mvp_objective: Optional[str] = None
    features: List[ReportMvpFeatureRow] = Field(default_factory=list)
    excluded_features: List[str] = Field(default_factory=list)


class ReportGtmChannelRow(BaseModel):
    channel: str
    target_audience: str
    approach: str
    priority: Optional[str] = None
    cost_level: Optional[str] = None
    success_metric: Optional[str] = None


class ReportGtmPhase(BaseModel):
    phase: str
    timeline: str
    objectives: List[str] = Field(default_factory=list)


class ReportGtmSection(BaseModel):
    available: bool = False
    status: str = "unavailable"
    unavailable_reason: Optional[str] = None
    market_positioning: str = ""
    unique_value_proposition: str = ""
    target_customers: str = ""
    early_customer_acquisition: List[str] = Field(default_factory=list)
    channels: List[ReportGtmChannelRow] = Field(default_factory=list)
    launch_phases: List[ReportGtmPhase] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)


class ReportFinalAssessment(BaseModel):
    main_opportunities: List[str] = Field(default_factory=list)
    main_challenges: List[str] = Field(default_factory=list)
    important_risks: List[str] = Field(default_factory=list)
    recommended_next_steps: List[str] = Field(default_factory=list)
    disclaimer: str = (
        "This report consolidates evidence-based and modeled outputs from WorthIt AI's completed analysis "
        "modules. It does not guarantee commercial success or failure, and modeled estimates or assumptions "
        "should be validated directly with target customers."
    )


class StructuredValidationReport(BaseModel):
    report_title: str
    startup_name: str
    industry: str
    generated_at: str
    status: Literal["completed", "partial"] = "completed"
    module_statuses: List[ReportModuleStatus] = Field(default_factory=list)
    unavailable_sections: List[str] = Field(default_factory=list)
    executive_summary: ReportExecutiveSummary
    idea_overview: ReportIdeaOverview
    market_opportunity: ReportMarketOpportunity
    customer_segmentation: List[ReportSegmentRow] = Field(default_factory=list)
    segmentation_available: bool = False
    segmentation_note: Optional[str] = None
    competitor_analysis: ReportCompetitorAnalysis
    swot_analysis: ReportSwotAnalysis
    risk_analysis: List[ReportRiskRow] = Field(default_factory=list)
    risk_available: bool = False
    risk_note: Optional[str] = None
    mvp_recommendations: ReportMvpSection
    go_to_market: ReportGtmSection
    final_assessment: ReportFinalAssessment
    research_resources: List[ReportResourceItem] = Field(default_factory=list)
    charts: List[ReportChartSpec] = Field(default_factory=list)


class ReportGenerateRequest(BaseModel):
    idea_id: Optional[int] = None
    extracted_details: Optional[Dict[str, Any]] = None
    market_opportunity: Optional[Any] = None
    market_opportunity_status: Optional[str] = None
    market_opportunity_error: Optional[str] = None
    competitor_analysis: Optional[Any] = None
    competitor_analysis_status: Optional[str] = None
    competitor_analysis_error: Optional[str] = None
    swot_risk_analysis: Optional[Any] = None
    swot_risk_analysis_status: Optional[str] = None
    swot_risk_analysis_error: Optional[str] = None
    mvp_recommendation: Optional[Any] = None
    gtm_strategy: Optional[Any] = None
    web_search_results: Optional[List[Dict[str, Any]]] = None


class ReportGenerateResponse(BaseModel):
    message: str
    report_id: int
    idea_id: Optional[int] = None
    startup_name: str
    industry: str
    status: str
    generated_at: str
    pdf_download_url: str
    report: StructuredValidationReport

    model_config = ConfigDict(from_attributes=True)
