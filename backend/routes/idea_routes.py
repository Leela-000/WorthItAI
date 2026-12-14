import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from database import SessionLocal

from models import (
    Idea,
    MarketOpportunityAnalysis,
    CompetitorAnalysis,
)

from schemas import (
    IdeaCreate,
    MarketOpportunityRequest,
    MarketOpportunityResponse,
)

from agents.idea_extraction import extract_idea
from agents.web_search import search_web
from agents.market_analysis import analyze_market

from agents.market_opportunity import (
    InvalidIdeaInputError,
    MarketAnalysisGenerationError,
    MarketResearchUnavailableError,
    analyze_market_opportunity,
)
from agents.competitor_analysis import (
    CompetitorAnalysisGenerationError,
    CompetitorResearchUnavailableError,
    InvalidCompetitorInputError,
    analyze_competitors,
)

from agents.competitor_agent import (
    CompetitorAnalysisError,
    analyze_competitors,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# ============================================================
# DATABASE DEPENDENCY
# ============================================================

def get_db():
    db = SessionLocal()

    try:
        yield db

    finally:
        db.close()


# ============================================================
# DATABASE PERSISTENCE HELPER
# ============================================================

def save_analysis(
    db: Session,
    model,
    idea_id: int,
    status: str,
    result_dict: dict | None = None,
    error_message: str | None = None,
) -> None:
    if not idea_id:
        return

    try:
        encoded_result = (
            json.dumps(jsonable_encoder(result))
            if result is not None
            else None
        )

        record = model(
            idea_id=idea_id,
            status=status,
            result_json=encoded_result,
            error_message=error,
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return True

    except Exception as exc:
        db.rollback()
        logger.warning(
            "Failed to persist market opportunity record (%s)",
            type(exc).__name__,
        )

        logger.exception(
            "Analysis persistence failed for %s: %s",
            model.__name__,
            type(exc).__name__,
        )

        if raise_on_error:
            raise

        return False


# ============================================================
# READ LATEST SAVED ANALYSIS
# ============================================================

def read_analysis_result(record):

    if not record or not record.result_json:
        return None

    try:
        return json.loads(record.result_json)

    except (json.JSONDecodeError, TypeError):
        logger.warning(
            "Invalid saved analysis JSON. Record ID: %s",
            record.id,
        )

        return None


def get_latest_analysis(db, model, idea_id: int):

    return (
        db.query(model)
        .filter(model.idea_id == idea_id)
        .order_by(model.id.desc())
        .first()
    )


# ============================================================
# API 1: SUBMIT STARTUP IDEA
# ============================================================

@router.post("/submit")
def submit_idea(idea: IdeaCreate, db: Session = Depends(get_db)):
    # Step 1: Extract idea details using Groq
    try:
        extracted_details = extract_idea(idea.idea_text)
    except Exception as exc:
        logger.error("Groq Idea Extraction Error (%s)", type(exc).__name__)
        raise HTTPException(
            status_code=502,
            detail="AI idea extraction failed. Please check your Groq API configuration.",
        )

    # STEP 2: Save startup idea

    new_idea = Idea(
        idea_text=idea.idea_text,
        startup_name=extracted_details.get("startup_name"),
        industry=extracted_details.get("industry"),
        problem=extracted_details.get("problem"),
        solution=extracted_details.get("solution"),
        target_audience=extracted_details.get("target_audience"),
        summary=extracted_details.get("summary"),
    )

    try:
        db.add(new_idea)
        db.commit()
        db.refresh(new_idea)

    except Exception:
        db.rollback()

        logger.exception("Failed to save submitted startup idea.")

        raise HTTPException(
            status_code=500,
            detail="Failed to save startup idea.",
        )

    # STEP 3: Prepare research query

    search_query = f"""
    Find similar startups, competitors and existing solutions.

    Industry: {extracted_details.get("industry")}
    Problem: {extracted_details.get("problem")}
    Solution: {extracted_details.get("solution")}
    Target Audience: {extracted_details.get("target_audience")}
    """

    # STEP 4: Tavily web search

    try:
        web_results = search_web(search_query)

    except Exception as exc:
        logger.exception(
            "Initial web search failed: %s",
            type(exc).__name__,
        )

        web_results = []

    # STEP 5: Milestone 1 market analysis

    # Step 5: Analyze market using Milestone 1 summary
    try:
        market_analysis = analyze_market(extracted_details, web_results)
    except Exception as exc:
        logger.warning("Milestone 1 Market Analysis Error (%s)", type(exc).__name__)
        market_analysis = {
            "market_insights": [],
            "existing_solutions": [],
            "research_signals": [],
        }

    # Step 6: Market Opportunity and Customer Segmentation Agent
    market_opportunity = None
    market_opportunity_status = "error"
    market_opportunity_error = None

    extracted_with_text = {
        **extracted_details,
        "idea_text": idea.idea_text,
    }

    # STEP 7: Market Opportunity Analysis

    market_opportunity = None
    market_opportunity_status = "error"
    market_opportunity_error = None

    try:
        mo_result = analyze_market_opportunity(
            extracted_details=extracted_with_text,
            existing_web_results=web_results,
        )

        market_opportunity = mo_result.model_dump()
        market_opportunity_status = mo_result.status

        _persist_market_opportunity(
            db=db,
            model=MarketOpportunityAnalysis,
            idea_id=new_idea.id,
            status=market_opportunity_status,
            result=market_opportunity,
        )

    except InvalidIdeaInputError as exc:
        market_opportunity_error = str(exc)
        logger.warning(
            "Market opportunity skipped due to incomplete extracted idea: %s",
            exc,
        )

        _persist_market_opportunity(
            db=db,
            model=MarketOpportunityAnalysis,
            idea_id=new_idea.id,
            status="error",
            error=market_opportunity_error,
        )

    except (
        MarketResearchUnavailableError,
        MarketAnalysisGenerationError,
    ) as exc:
        market_opportunity_error = str(exc)
        logger.error("Market opportunity agent error: %s", exc)

        _persist_market_opportunity(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status=competitor_analysis_status,
            result=competitor_analysis,
            error=competitor_analysis_error,
        )

    except CompetitorAnalysisError as exc:
        competitor_analysis_error = str(exc)
        competitor_analysis_status = "error"

        logger.error(
            "Competitor analysis failed: %s",
            exc,
        )

        save_analysis(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status="error",
            error=competitor_analysis_error,
        )

    except Exception as exc:
        market_opportunity_error = (
            "Market opportunity analysis encountered an unexpected error."
        )
        logger.error(
            "Unexpected market opportunity failure (%s)",
            type(exc).__name__,
        )

        _persist_market_opportunity(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status="error",
            error=competitor_analysis_error,
        )

    # Step 7: Competitor Analysis Agent
    # Its failure does not fail the entire idea submission.
    competitor_analysis = None
    competitor_analysis_status = "error"
    competitor_analysis_error = None

    segment_context = (
        market_opportunity if isinstance(market_opportunity, dict) else {}
    )

    try:
        competitor_result = analyze_competitors(
            extracted_details=extracted_with_text,
            customer_segments=segment_context.get("customer_segments"),
            recommended_target_segment=segment_context.get(
                "recommended_target_segment"
            ),
            existing_sources=segment_context.get("sources"),
            existing_web_results=web_results,
        )

        competitor_analysis = competitor_result.model_dump()
        competitor_analysis_status = competitor_result.status

    except InvalidCompetitorInputError as exc:
        competitor_analysis_error = str(exc)
        logger.warning(
            "Competitor analysis skipped due to incomplete extracted idea: %s",
            exc,
        )

    except (
        CompetitorResearchUnavailableError,
        CompetitorAnalysisGenerationError,
    ) as exc:
        competitor_analysis_error = str(exc)
        logger.error("Competitor analysis agent error: %s", exc)

    except Exception as exc:
        competitor_analysis_error = (
            "Competitor analysis encountered an unexpected error."
        )
        logger.error(
            "Unexpected competitor analysis failure (%s)",
            type(exc).__name__,
        )

    # Step 8: Return complete response
    return {
        "message": "Idea submitted and analyzed successfully!",
        "idea_id": new_idea.id,
        "extracted_details": extracted_details,
        "web_search_results": web_results,
        "market_analysis": market_analysis,
        "market_opportunity": market_opportunity,
        "market_opportunity_status": market_opportunity_status,
        "market_opportunity_error": market_opportunity_error,
        "competitor_analysis": competitor_analysis,
        "competitor_analysis_status": competitor_analysis_status,
        "competitor_analysis_error": competitor_analysis_error,
    }


# API 1b: Run or re-run Market Opportunity independently
@router.post(
    "/market-opportunity",
    response_model=MarketOpportunityResponse,
)
def run_market_opportunity(
    payload: MarketOpportunityRequest,
    db: Session = Depends(get_db),
):

    try:
        mo_result = analyze_market_opportunity(
            extracted_details=payload.extracted_details,
            existing_web_results=payload.existing_web_results,
        )

    except InvalidIdeaInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except (
        MarketResearchUnavailableError,
        MarketAnalysisGenerationError,
    ) as exc:
        _persist_market_opportunity(
            db=db,
            idea_id=payload.idea_id,
            status="error",
            error_message=str(exc),
        )
        raise HTTPException(status_code=502, detail=str(exc))

    except Exception as exc:
        logger.error(
            "Unexpected market-opportunity endpoint failure (%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="Market opportunity analysis failed unexpectedly.",
        )

    result_dict = mo_result.model_dump()

    if payload.idea_id:
        idea_exists = (
            db.query(Idea.id)
            .filter(Idea.id == payload.idea_id)
            .first()
        )

        if idea_exists:
            save_analysis(
                db=db,
                model=MarketOpportunityAnalysis,
                idea_id=payload.idea_id,
                status=mo_result.status,
                result=result_dict,
            )

    return MarketOpportunityResponse(
        message="Market opportunity analysis completed successfully!",
        idea_id=payload.idea_id,
        status=mo_result.status,
        market_opportunity_status=mo_result.status,
        market_opportunity=mo_result,
        error=None,
    )


# API 1c: Run competitor analysis independently
# Keep this endpoint before GET /{idea_id}.
@router.post(
    "/competitor-analysis",
    response_model=CompetitorAnalysisResponse,
)
def run_competitor_analysis(payload: CompetitorAnalysisRequest):
    try:
        competitor_result = analyze_competitors(
            extracted_details=payload.extracted_details,
            customer_segments=payload.customer_segments,
            recommended_target_segment=payload.recommended_target_segment,
            existing_sources=payload.existing_sources,
            existing_web_results=payload.existing_web_results,
        )

    except InvalidCompetitorInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except (
        CompetitorResearchUnavailableError,
        CompetitorAnalysisGenerationError,
    ) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    except Exception as exc:
        logger.error(
            "Unexpected competitor-analysis endpoint failure (%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="Competitor analysis failed unexpectedly.",
        )

    return CompetitorAnalysisResponse(
        message="Competitor analysis completed successfully!",
        idea_id=payload.idea_id,
        competitor_analysis_status=competitor_result.status,
        competitor_analysis=competitor_result,
        error=None,
    )


# API 2: Retrieve all submitted ideas
@router.get("/")
def get_all_ideas(db: Session = Depends(get_db)):
    ideas = db.query(Idea).order_by(Idea.id.desc()).all()

    return {
        "message": "Ideas retrieved successfully!",
        "total_ideas": len(ideas),
        "ideas": [
            {
                "id": idea.id,
                "idea_text": idea.idea_text,
                "startup_name": idea.startup_name,
                "industry": idea.industry,
                "problem": idea.problem,
                "solution": idea.solution,
                "target_audience": idea.target_audience,
                "summary": idea.summary,
                "created_at": idea.created_at,
            }
            for idea in ideas
        ],
    }


# ============================================================
# API 5: RETRIEVE ONE IDEA WITH LATEST ANALYSES
# ============================================================

@router.get("/{idea_id}")
def get_idea_by_id(
    idea_id: int,
    db: Session = Depends(get_db),
):
    idea = db.query(Idea).filter(Idea.id == idea_id).first()

    if not idea:
        raise HTTPException(
            status_code=404,
            detail="Idea not found!",
        )

    # STEP 2: Retrieve latest Market Opportunity analysis

    latest_market = get_latest_analysis(
        db,
        MarketOpportunityAnalysis,
        idea_id,
    )

    mo_payload = None

    if latest_mo and latest_mo.result_json:
        try:
            mo_payload = json.loads(latest_mo.result_json)
        except json.JSONDecodeError:
            mo_payload = None

    return {
        "message": "Idea retrieved successfully!",

        "idea": {
            "id": idea.id,
            "idea_text": idea.idea_text,
            "startup_name": idea.startup_name,
            "industry": idea.industry,
            "problem": idea.problem,
            "solution": idea.solution,
            "target_audience": idea.target_audience,
            "summary": idea.summary,
            "created_at": idea.created_at,
        },
        "market_opportunity": mo_payload,
        "market_opportunity_status": (
            latest_mo.status if latest_mo else None
        ),
        "market_opportunity_error": (
            latest_mo.error_message if latest_mo else None
        ),
    }