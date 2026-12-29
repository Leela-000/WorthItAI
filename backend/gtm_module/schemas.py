from typing import Any, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class GTMSourceReference(BaseModel):
    title: str
    url: str
    source: Optional[str] = None
    published_date: Optional[str] = None


class MarketPositioning(BaseModel):
    product_positioning: str = ""
    unique_value_proposition: str = ""
    customer_problem: str = ""
    main_differentiators: List[str] = Field(default_factory=list)
    competitive_positioning: str = ""
    brand_messaging: str = ""
    positioning_statement: str = ""


class FirstCustomerAcquisition(BaseModel):
    recommended_initial_segment: str = ""
    ideal_early_adopter_profile: str = ""
    customer_characteristics: List[str] = Field(default_factory=list)
    customer_pain_points: List[str] = Field(default_factory=list)
    why_target_first: str = ""
    where_and_how_to_reach: List[str] = Field(default_factory=list)
    initial_validation_approach: str = ""


class AcquisitionChannel(BaseModel):
    channel: str
    target_audience: str = ""
    suitability_reason: str = ""
    implementation_approach: str = ""
    expected_benefits: str = ""
    cost_level: Literal["Low", "Medium", "High"] = "Medium"
    priority: Literal["High", "Medium", "Low"] = "Medium"
    success_metric: str = ""


class MarketingStrategy(BaseModel):
    marketing_objectives: List[str] = Field(default_factory=list)
    core_messaging: str = ""
    content_themes: List[str] = Field(default_factory=list)
    campaign_ideas: List[str] = Field(default_factory=list)
    customer_engagement_approach: str = ""
    initial_launch_campaign: str = ""
    marketing_priorities: List[str] = Field(default_factory=list)


class RoadmapPhase(BaseModel):
    phase_label: str = ""
    timeline: str = ""
    objectives: List[str] = Field(default_factory=list)
    activities: List[str] = Field(default_factory=list)
    tasks: List[str] = Field(default_factory=list)
    deliverables: List[str] = Field(default_factory=list)
    priority: Literal["High", "Medium", "Low"] = "Medium"
    success_criteria: List[str] = Field(default_factory=list)


class LaunchRoadmap(BaseModel):
    pre_launch: RoadmapPhase = Field(default_factory=RoadmapPhase)
    launch: RoadmapPhase = Field(default_factory=RoadmapPhase)
    post_launch: RoadmapPhase = Field(default_factory=RoadmapPhase)


class BudgetCategoryItem(BaseModel):
    category: str
    suggested_allocation: str = ""
    rationale: str = ""


class BudgetAndResources(BaseModel):
    budget_categories: List[BudgetCategoryItem] = Field(default_factory=list)
    human_resources: List[str] = Field(default_factory=list)
    technical_resources: List[str] = Field(default_factory=list)
    low_cost_alternatives: List[str] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    estimate_disclaimer: str = (
        "Budget allocations are planning estimates and assumptions, not verified market cost benchmarks."
    )


class GTMKPIItem(BaseModel):
    metric: str
    meaning: str = ""
    why_it_matters: str = ""
    how_to_measure: str = ""
    monitoring_frequency: str = ""


class GTMRiskItem(BaseModel):
    category: str = "Market Entry"
    risk: str
    evidence_basis: str = "Assumption requiring validation"
    mitigation_strategy: str = ""
    contingency_action: str = ""


class GTMStrategyResult(BaseModel):
    status: Literal["completed", "partial"] = "completed"
    startup_name: str = ""
    industry: str = ""
    market_positioning: MarketPositioning = Field(default_factory=MarketPositioning)
    first_customer_acquisition: FirstCustomerAcquisition = Field(default_factory=FirstCustomerAcquisition)
    customer_acquisition_channels: List[AcquisitionChannel] = Field(default_factory=list)
    marketing_strategy: MarketingStrategy = Field(default_factory=MarketingStrategy)
    launch_roadmap: LaunchRoadmap = Field(default_factory=LaunchRoadmap)
    budget_and_resources: BudgetAndResources = Field(default_factory=BudgetAndResources)
    kpis_and_measurement: List[GTMKPIItem] = Field(default_factory=list)
    risks_and_contingency: List[GTMRiskItem] = Field(default_factory=list)
    sources: List[GTMSourceReference] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    used_additional_web_research: bool = False


class GTMGenerateRequest(BaseModel):
    idea_id: Optional[int] = None
    extracted_details: dict[str, Any] = Field(
        ...,
        description="Extracted startup idea details",
    )
    market_overview: Optional[Any] = None
    market_demand: Optional[Any] = None
    market_size: Optional[Any] = None
    market_opportunity: Optional[Any] = None
    customer_segments: Optional[Any] = None
    recommended_target_segment: Optional[Any] = None
    competitor_analysis: Optional[Any] = None
    mvp_recommendations: Optional[Any] = None
    swot_analysis: Optional[Any] = None
    existing_sources: Optional[List[dict[str, Any]]] = None


class GTMGenerateResponse(BaseModel):
    message: str
    id: int
    idea_id: Optional[int] = None
    startup_name: Optional[str] = None
    industry: Optional[str] = None
    status: str
    gtm_strategy: GTMStrategyResult

    model_config = ConfigDict(from_attributes=True)
