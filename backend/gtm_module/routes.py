import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from agents.go_to_market_agent import (
    GTMConfigurationError,
    GTMGenerationError,
    InvalidGTMInputError,
    generate_gtm_strategy,
)
from .database import get_db
from .models import GTMStrategy
from .schemas import GTMGenerateRequest, GTMGenerateResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/gtm",
    tags=["Go-To-Market Strategy"],
)


@router.post("/generate", response_model=GTMGenerateResponse)
def generate_gtm(
    request: GTMGenerateRequest,
    db: Session = Depends(get_db),
):
    """Generate and persist a Go-To-Market strategy for a startup idea."""
    try:
        result = generate_gtm_strategy(
            extracted_details=request.extracted_details,
            market_overview=request.market_overview,
            market_demand=request.market_demand,
            market_size=request.market_size,
            market_opportunity=request.market_opportunity,
            customer_segments=request.customer_segments,
            recommended_target_segment=request.recommended_target_segment,
            competitor_analysis=request.competitor_analysis,
            mvp_recommendations=request.mvp_recommendations,
            swot_analysis=request.swot_analysis,
            existing_sources=request.existing_sources,
        )
    except InvalidGTMInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except GTMConfigurationError as exc:
        logger.error("GTM configuration error: %s", exc)
        raise HTTPException(status_code=503, detail=str(exc))
    except GTMGenerationError as exc:
        logger.error("GTM generation failed: %s", exc)
        raise HTTPException(status_code=502, detail=str(exc))
    except Exception:
        logger.exception("Unexpected error during GTM generation.")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while generating the Go-To-Market strategy.",
        )

    encoded_result = jsonable_encoder(result)
    encoded_input = jsonable_encoder(request)

    try:
        record = GTMStrategy(
            idea_id=request.idea_id,
            startup_name=result.startup_name,
            industry=result.industry,
            status=result.status,
            input_context=encoded_input,
            strategy_result=encoded_result,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        logger.exception("Failed to save GTM strategy record.")
        raise HTTPException(
            status_code=500,
            detail="GTM strategy was generated but could not be saved to the database.",
        )

    return GTMGenerateResponse(
        message="Go-To-Market strategy generated successfully.",
        id=record.id,
        idea_id=record.idea_id,
        startup_name=record.startup_name,
        industry=record.industry,
        status=record.status,
        gtm_strategy=result,
    )


@router.get("/{idea_id}")
def get_gtm_by_idea_id(
    idea_id: int,
    db: Session = Depends(get_db),
):
    """Retrieve the latest saved Go-To-Market strategy for an idea ID."""
    record = (
        db.query(GTMStrategy)
        .filter(GTMStrategy.idea_id == idea_id)
        .order_by(GTMStrategy.id.desc())
        .first()
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Go-To-Market strategy not found for this idea.",
        )

    return {
        "id": record.id,
        "idea_id": record.idea_id,
        "startup_name": record.startup_name,
        "industry": record.industry,
        "status": record.status,
        "gtm_strategy": record.strategy_result,
        "created_at": record.created_at,
    }
