import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import MVPRecommendation
from .schemas import MVPRecommendationRequest

from agents.mvp_feature_recommendation import recommend_mvp_features


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/mvp",
    tags=["MVP Feature Recommendations"]
)


def validate_startup_details(details: dict):
    """Validate essential startup information."""

    if not details:
        raise HTTPException(
            status_code=400,
            detail="Startup idea details cannot be empty."
        )

    missing_fields = []

    required_fields = [
        "problem",
        "solution"
    ]

    for field in required_fields:
        value = details.get(field)

        if not isinstance(value, str) or not value.strip():
            missing_fields.append(field)

    if not (
        isinstance(details.get("target_audience"), str)
        and details["target_audience"].strip()
    ) and not (
        isinstance(details.get("target_customer"), str)
        and details["target_customer"].strip()
    ):
        missing_fields.append("target_audience or target_customer")

    if not (
        isinstance(details.get("summary"), str)
        and details["summary"].strip()
    ) and not (
        isinstance(details.get("idea_text"), str)
        and details["idea_text"].strip()
    ):
        missing_fields.append("summary or idea_text")

    if missing_fields:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "Startup idea details are incomplete.",
                "missing_fields": missing_fields
            }
        )


@router.post("/recommendations")
def generate_recommendation(
    request: MVPRecommendationRequest,
    db: Session = Depends(get_db)
):
    """Generate and save MVP feature recommendations."""

    extracted_details = request.extracted_details

    validate_startup_details(extracted_details)

    # Create a separate normalized copy.
    # Do not modify the original extracted details.
    agent_details = dict(extracted_details)

    startup_name = str(
        extracted_details.get("startup_name") or "Unnamed Startup"
    ).strip()

    industry = str(
        extracted_details.get("industry") or "Industry Not Specified"
    ).strip()

    agent_details["startup_name"] = startup_name
    agent_details["industry"] = industry

    try:
        result = recommend_mvp_features(
            extracted_details=agent_details,
            customer_segments=request.customer_segments,
            recommended_target_segment=request.recommended_target_segment,
            market_opportunity=request.market_opportunity,
            market_demand=request.market_demand,
            competitor_analysis=request.competitor_analysis
        )

        record = MVPRecommendation(
            startup_name=startup_name,
            industry=industry,
            extracted_details=extracted_details,
            recommendation_result=result,
            status="completed"
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return {
            "message": "MVP recommendations generated successfully.",
            "id": record.id,
            "startup_name": record.startup_name,
            "industry": record.industry,
            "status": record.status,
            "recommendation_result": result
        }

    except (ValueError, RuntimeError) as exc:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(exc)
        )

    except Exception:
        db.rollback()

        logger.exception(
            "Unexpected error while generating MVP recommendations."
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "An internal error occurred while generating MVP "
                "recommendations. Please try again later."
            )
        )


@router.get("/recommendations")
def get_recommendations(
    db: Session = Depends(get_db)
):
    """Retrieve all saved MVP recommendations."""

    records = (
        db.query(MVPRecommendation)
        .order_by(MVPRecommendation.created_at.desc())
        .all()
    )

    return [
        {
            "id": record.id,
            "startup_name": record.startup_name,
            "industry": record.industry,
            "status": record.status,
            "created_at": record.created_at
        }
        for record in records
    ]


@router.get("/recommendations/{recommendation_id}")
def get_recommendation(
    recommendation_id: int,
    db: Session = Depends(get_db)
):
    """Retrieve one saved MVP recommendation."""

    record = (
        db.query(MVPRecommendation)
        .filter(MVPRecommendation.id == recommendation_id)
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="MVP recommendation not found."
        )

    return {
        "id": record.id,
        "startup_name": record.startup_name,
        "industry": record.industry,
        "status": record.status,
        "extracted_details": record.extracted_details,
        "recommendation_result": record.recommendation_result,
        "created_at": record.created_at
    }
