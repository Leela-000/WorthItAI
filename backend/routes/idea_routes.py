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
    CompetitorAnalysisRequest,
    CompetitorAnalysisResponse,
    SwotRiskAnalysisRequest,
    SwotRiskAnalysisResponse,
)

from agents.idea_extraction import (
    IdeaExtractionConfigError,
    IdeaExtractionError,
    extract_idea,
)

from agents.web_search import search_web
from agents.market_analysis import analyze_market

from agents.market_opportunity import (
    InvalidIdeaInputError,
    MarketAnalysisGenerationError,
    MarketResearchUnavailableError,
    analyze_market_opportunity,
)

from agents.competitor_analysis import (
    InvalidCompetitorInputError,
    CompetitorResearchUnavailableError,
    CompetitorAnalysisGenerationError,
    analyze_competitors,
)

from agents.swot_risk_analysis import (
    InvalidSwotInputError,
    SwotResearchUnavailableError,
    SwotAnalysisGenerationError,
    analyze_swot_risk,
)


class CompetitorAnalysisError(RuntimeError):
    """Backward-compatible competitor analysis exception."""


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
    result=None,
    error=None,
    raise_on_error: bool = False,
):
    """
    Save Market Opportunity or Competitor Analysis.

    Every execution creates a new record.
    Existing records are never overwritten.
    """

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

    except Exception:
        db.rollback()

        logger.exception(
            "Analysis persistence failed for %s.",
            model.__name__,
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


def get_latest_valid_analysis(db, model, idea_id: int):
    """
    Retrieve the latest successfully completed analysis
    containing a saved result.

    Failed or empty analysis records are ignored.
    """

    records = (
        db.query(model)
        .filter(
            model.idea_id == idea_id,
            model.status == "completed",
            model.result_json.isnot(None),
        )
        .order_by(model.id.desc())
        .all()
    )

    for record in records:
        result = read_analysis_result(record)

        if isinstance(result, dict) and result:
            return record

    return None


# ============================================================
# API 1: SUBMIT STARTUP IDEA
# ============================================================

@router.post("/submit")
def submit_idea(
    idea: IdeaCreate,
    db: Session = Depends(get_db),
):
    if not idea.idea_text or not idea.idea_text.strip():
        raise HTTPException(
            status_code=400,
            detail="Startup idea text cannot be empty.",
        )

    # STEP 1: Extract startup details

    try:
        extracted_details = extract_idea(idea.idea_text)

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except IdeaExtractionConfigError as exc:
        logger.error(
            "Idea extraction configuration error: %s",
            exc,
        )

        raise HTTPException(
            status_code=503,
            detail=str(exc),
        )

    except IdeaExtractionError as exc:
        logger.error(
            "Idea extraction failed: %s",
            exc,
        )

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except Exception as exc:
        logger.exception(
            "Idea extraction failed: %s",
            type(exc).__name__,
        )

        raise HTTPException(
            status_code=502,
            detail=(
                "AI idea extraction failed unexpectedly. "
                "Please retry or verify your Groq API configuration."
            ),
        )

    if not isinstance(extracted_details, dict):
        raise HTTPException(
            status_code=502,
            detail="AI returned invalid extracted idea details.",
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

    try:
        market_analysis = analyze_market(
            extracted_details,
            web_results,
        )

    except Exception as exc:
        logger.warning(
            "Milestone 1 market analysis failed: %s",
            type(exc).__name__,
        )

        market_analysis = {
            "market_insights": [],
            "existing_solutions": [],
            "research_signals": [],
        }

    # STEP 6: Prepare extracted details with original idea text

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

        market_opportunity = mo_result.model_dump(mode="json")
        market_opportunity_status = mo_result.status

        save_analysis(
            db=db,
            model=MarketOpportunityAnalysis,
            idea_id=new_idea.id,
            status=market_opportunity_status,
            result=market_opportunity,
        )

    except InvalidIdeaInputError as exc:
        market_opportunity_error = str(exc)

        logger.warning(
            "Market Opportunity skipped: %s",
            exc,
        )

        save_analysis(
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

        logger.error(
            "Market Opportunity failed: %s",
            exc,
        )

        save_analysis(
            db=db,
            model=MarketOpportunityAnalysis,
            idea_id=new_idea.id,
            status="error",
            error=market_opportunity_error,
        )

    except Exception as exc:
        market_opportunity_error = (
            "Market opportunity analysis encountered an unexpected error."
        )

        logger.exception(
            "Unexpected Market Opportunity failure: %s",
            type(exc).__name__,
        )

        save_analysis(
            db=db,
            model=MarketOpportunityAnalysis,
            idea_id=new_idea.id,
            status="error",
            error=market_opportunity_error,
        )

    # STEP 8: Competitor Discovery and Comparison

    competitor_analysis = None
    competitor_analysis_status = "error"
    competitor_analysis_error = None

    segment_context = (
        market_opportunity
        if isinstance(market_opportunity, dict)
        else {}
    )

    try:
        competitor_result = analyze_competitors(
            extracted_details=extracted_with_text,
            customer_segments=segment_context.get("customer_segments"),
            recommended_target_segment=segment_context.get(
                "recommended_target_segment"
            ),
            existing_sources=segment_context.get("sources") or web_results,
            existing_web_results=web_results,
        )

        competitor_analysis = jsonable_encoder(competitor_result)

        if not isinstance(competitor_analysis, dict):
            raise CompetitorAnalysisGenerationError(
                "Competitor agent returned an invalid result."
            )

        competitor_analysis_error = competitor_analysis.get("error")

        competitor_analysis_status = (
            "error"
            if competitor_analysis_error
            else competitor_analysis.get("status", "completed")
        )

        save_analysis(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status=competitor_analysis_status,
            result=competitor_analysis,
            error=competitor_analysis_error,
        )

    except (
        InvalidCompetitorInputError,
        CompetitorResearchUnavailableError,
        CompetitorAnalysisGenerationError,
    ) as exc:

        competitor_analysis_error = str(exc)
        competitor_analysis_status = "error"

        # Preserve the existing API response contract.
        # Only missing Groq configuration returns an error object.

        if "Groq API key is not configured" in str(exc):
            competitor_analysis = {
                "status": "error",
                "error": competitor_analysis_error,
            }
        else:
            competitor_analysis = None

        logger.error(
            "Competitor analysis failed: %s",
            exc,
        )

        save_analysis(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status="error",
            result=competitor_analysis,
            error=competitor_analysis_error,
        )

    except Exception as exc:

        competitor_analysis_error = (
            "Competitor analysis encountered an unexpected error."
        )

        competitor_analysis_status = "error"
        competitor_analysis = None

        logger.exception(
            "Unexpected competitor analysis failure: %s",
            type(exc).__name__,
        )

        save_analysis(
            db=db,
            model=CompetitorAnalysis,
            idea_id=new_idea.id,
            status="error",
            result=None,
            error=competitor_analysis_error,
        )

    # STEP 9: SWOT and Risk Analysis

    swot_risk_analysis = None
    swot_risk_analysis_status = "error"
    swot_risk_analysis_error = None

    swot_existing_sources = []

    if isinstance(market_opportunity, dict):
        swot_existing_sources.extend(
            market_opportunity.get("sources") or []
        )

    if isinstance(competitor_analysis, dict):
        swot_existing_sources.extend(
            competitor_analysis.get("sources") or []
        )

    try:
        swot_result = analyze_swot_risk(
            extracted_details=extracted_with_text,
            market_opportunity=market_opportunity,
            competitor_analysis=competitor_analysis,
            existing_sources=swot_existing_sources,
            existing_web_results=web_results,
        )

        if hasattr(swot_result, "model_dump"):
            swot_risk_analysis = swot_result.model_dump(mode="json")
            swot_risk_analysis_status = swot_result.status

        elif isinstance(swot_result, dict):
            swot_risk_analysis = swot_result
            swot_risk_analysis_status = swot_result.get(
                "status",
                "completed",
            )

        else:
            raise SwotAnalysisGenerationError(
                "SWOT agent returned an invalid result."
            )

    except InvalidSwotInputError as exc:
        swot_risk_analysis_error = str(exc)

        logger.warning(
            "SWOT analysis input was invalid: %s",
            exc,
        )

    except (
        SwotResearchUnavailableError,
        SwotAnalysisGenerationError,
    ) as exc:
        swot_risk_analysis_error = str(exc)

        logger.error(
            "SWOT analysis failed: %s",
            exc,
        )

    except Exception as exc:
        swot_risk_analysis_error = (
            "SWOT and risk analysis encountered an unexpected error."
        )

        logger.exception(
            "Unexpected SWOT analysis failure: %s",
            type(exc).__name__,
        )

    # STEP 10: Return complete response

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
        "swot_risk_analysis": swot_risk_analysis,
        "swot_risk_analysis_status": swot_risk_analysis_status,
        "swot_risk_analysis_error": swot_risk_analysis_error,
    }


# ============================================================
# API 2: RUN / RERUN MARKET OPPORTUNITY ANALYSIS
# ============================================================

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
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except (
        MarketResearchUnavailableError,
        MarketAnalysisGenerationError,
    ) as exc:

        if payload.idea_id:
            save_analysis(
                db=db,
                model=MarketOpportunityAnalysis,
                idea_id=payload.idea_id,
                status="error",
                error=str(exc),
            )

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except Exception:
        logger.exception(
            "Unexpected Market Opportunity endpoint failure."
        )

        raise HTTPException(
            status_code=502,
            detail="Market opportunity analysis failed unexpectedly.",
        )

    result_dict = mo_result.model_dump(mode="json")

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


# ============================================================
# API 3: RERUN COMPETITOR ANALYSIS FOR A SAVED IDEA
# ============================================================

@router.post("/{idea_id}/competitor-analysis")
def rerun_competitor_analysis(
    idea_id: int,
    db: Session = Depends(get_db),
):
    idea = db.query(Idea).filter(Idea.id == idea_id).first()

    if not idea:
        raise HTTPException(
            status_code=404,
            detail="Idea not found!",
        )

    latest_market = get_latest_valid_analysis(
        db,
        MarketOpportunityAnalysis,
        idea_id,
    )

    market_result = read_analysis_result(latest_market)

    if not isinstance(market_result, dict):
        market_result = {}

    extracted_details = {
        "startup_name": idea.startup_name,
        "industry": idea.industry,
        "problem": idea.problem,
        "solution": idea.solution,
        "target_audience": idea.target_audience,
        "summary": idea.summary,
        "idea_text": idea.idea_text,
    }

    try:
        competitor_result = analyze_competitors(
            extracted_details=extracted_details,
            customer_segments=market_result.get("customer_segments"),
            recommended_target_segment=market_result.get(
                "recommended_target_segment"
            ),
            existing_sources=market_result.get("sources"),
        )

        competitor_payload = jsonable_encoder(competitor_result)

        if not isinstance(competitor_payload, dict):
            raise CompetitorAnalysisGenerationError(
                "Competitor agent returned an invalid result."
            )

        competitor_status = str(
            competitor_payload.get("status", "completed")
        ).strip().lower()

        if competitor_status == "error" or competitor_payload.get("error"):
            raise CompetitorAnalysisGenerationError(
                str(
                    competitor_payload.get(
                        "error",
                        "Competitor analysis generation failed.",
                    )
                )
            )

        save_analysis(
            db=db,
            model=CompetitorAnalysis,
            idea_id=idea_id,
            status=competitor_status,
            result=competitor_payload,
            raise_on_error=True,
        )

        return {
            "message": "Competitor analysis completed successfully!",
            "idea_id": idea_id,
            "competitor_analysis_status": competitor_status,
            "competitor_analysis": competitor_payload,
        }

    except InvalidCompetitorInputError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except (
        CompetitorAnalysisError,
        CompetitorResearchUnavailableError,
        CompetitorAnalysisGenerationError,
    ) as exc:
        # Do not save a failed rerun.
        # The previous successful analysis remains untouched.

        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Unexpected competitor analysis rerun failure for idea %s.",
            idea_id,
        )

        raise HTTPException(
            status_code=500,
            detail="Competitor analysis rerun failed unexpectedly.",
        )


# ============================================================
# API 4: STANDALONE COMPETITOR ANALYSIS
# ============================================================

@router.post(
    "/competitor-analysis",
    response_model=CompetitorAnalysisResponse,
)
def run_competitor_analysis(
    payload: CompetitorAnalysisRequest,
):
    try:
        result = analyze_competitors(
            extracted_details=payload.extracted_details,
            customer_segments=payload.customer_segments,
            recommended_target_segment=payload.recommended_target_segment,
            existing_sources=payload.existing_sources,
            existing_web_results=payload.existing_web_results,
        )

        return CompetitorAnalysisResponse(
            message="Competitor analysis completed successfully!",
            idea_id=payload.idea_id,
            competitor_analysis_status=result.status,
            competitor_analysis=result,
            error=None,
        )

    except InvalidCompetitorInputError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except (
        CompetitorResearchUnavailableError,
        CompetitorAnalysisGenerationError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except Exception:
        logger.exception(
            "Unexpected standalone competitor analysis failure"
        )

        raise HTTPException(
            status_code=500,
            detail="Competitor analysis failed unexpectedly.",
        )


# ============================================================
# API 5: RETRIEVE ALL SUBMITTED IDEAS
# ============================================================

@router.get("/")
def get_all_ideas(
    db: Session = Depends(get_db),
):

    ideas = (
        db.query(Idea)
        .order_by(Idea.id.desc())
        .all()
    )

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
# API 6: RUN / RERUN SWOT AND RISK ANALYSIS
# ============================================================

@router.post(
    "/swot-risk-analysis",
    response_model=SwotRiskAnalysisResponse,
)
def run_swot_risk_analysis(
    payload: SwotRiskAnalysisRequest,
):
    """Run SWOT and risk analysis using the supplied research context."""

    try:
        result = analyze_swot_risk(
            extracted_details=payload.extracted_details,
            market_opportunity=payload.market_opportunity,
            competitor_analysis=payload.competitor_analysis,
            existing_sources=payload.existing_sources,
            existing_web_results=payload.existing_web_results,
        )

        return SwotRiskAnalysisResponse(
            message="SWOT and risk analysis completed successfully!",
            idea_id=payload.idea_id,
            swot_risk_analysis_status=result.status,
            swot_risk_analysis=result,
            error=None,
        )

    except InvalidSwotInputError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        )

    except (
        SwotResearchUnavailableError,
        SwotAnalysisGenerationError,
    ) as exc:
        raise HTTPException(
            status_code=502,
            detail=str(exc),
        )

    except Exception as exc:
        logger.exception(
            "Unexpected SWOT analysis endpoint failure."
        )

        raise HTTPException(
            status_code=502,
            detail="SWOT and risk analysis failed unexpectedly.",
        ) from exc


# ============================================================
# API 7: RETRIEVE ONE IDEA WITH LATEST ANALYSES
# ============================================================

@router.get("/{idea_id}")
def get_idea_by_id(
    idea_id: int,
    db: Session = Depends(get_db),
):

    idea = (
        db.query(Idea)
        .filter(Idea.id == idea_id)
        .first()
    )

    if not idea:
        raise HTTPException(
            status_code=404,
            detail="Idea not found!",
        )

    latest_market = get_latest_analysis(
        db,
        MarketOpportunityAnalysis,
        idea_id,
    )

    market_payload = read_analysis_result(latest_market)

    latest_competitor = get_latest_analysis(
        db,
        CompetitorAnalysis,
        idea_id,
    )

    competitor_payload = read_analysis_result(latest_competitor)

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

        "market_opportunity": market_payload,

        "market_opportunity_status": (
            latest_market.status
            if latest_market
            else None
        ),

        "market_opportunity_error": (
            latest_market.error_message
            if latest_market
            else None
        ),

        "competitor_analysis": competitor_payload,

        "competitor_analysis_status": (
            latest_competitor.status
            if latest_competitor
            else None
        ),

        "competitor_analysis_error": (
            latest_competitor.error_message
            if latest_competitor
            else None
        ),
    }