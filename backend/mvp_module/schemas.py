from typing import Any, Optional

from pydantic import BaseModel, Field, ConfigDict


class MVPRecommendationRequest(BaseModel):
    extracted_details: dict[str, Any] = Field(
        ...,
        description="Extracted startup idea details"
    )

    customer_segments: Optional[Any] = None
    recommended_target_segment: Optional[Any] = None
    market_opportunity: Optional[Any] = None
    market_demand: Optional[Any] = None
    competitor_analysis: Optional[Any] = None


class MVPRecommendationResponse(BaseModel):
    id: int
    startup_name: Optional[str] = None
    industry: Optional[str] = None
    status: str
    recommendation_result: Optional[dict[str, Any]] = None
    error_message: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)