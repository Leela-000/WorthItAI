import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Idea, MarketOpportunityAnalysis

from schemas import (
    CompetitorAnalysisRequest,
    CompetitorAnalysisResponse,
    IdeaCreate,
    MarketOpportunityRequest,
    MarketOpportunityResponse,
    SwotRiskAnalysisRequest,
    SwotRiskAnalysisResponse,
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
from agents.swot_risk_analysis import (
    InvalidSwotInputError,
    SwotAnalysisGenerationError,
    SwotResearchUnavailableError,
    analyze_swot_risk,
)

logger = logging.getLogger(__name__)
router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _persist_market_opportunity(
    db: Session,
    idea_id: int | None,
    status: str,
    result_dict: dict | None = None,
    error_message: str | None = None,
) -> None:
    if not idea_id:
        return

    try:
        record = MarketOpportunityAnalysis(
            idea_id=idea_id,
            status=status,
            result_json=json.dumps(result_dict) if result_dict is not None else None,
            error_message=error_message,
        )
        db.add(record)
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.warning(
            "Failed to persist market opportunity record (%s)",
            type(exc).__name__,
        )


# API 1: Submit a startup idea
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

    # Step 2: Save idea details in database
    new_idea = Idea(
        idea_text=idea.idea_text,
        startup_name=extracted_details.get("startup_name"),
        industry=extracted_details.get("industry"),
        problem=extracted_details.get("problem"),
        solution=extracted_details.get("solution"),
        target_audience=extracted_details.get("target_audience"),
        summary=extracted_details.get("summary"),
    )

    db.add(new_idea)
    db.commit()
    db.refresh(new_idea)

    # Step 3: Prepare Tavily search query
    search_query = f"""
    Find similar startups, competitors and existing solutions.

    Industry: {extracted_details.get("industry")}
    Problem: {extracted_details.get("problem")}
    Solution: {extracted_details.get("solution")}
    Target Audience: {extracted_details.get("target_audience")}
    """

    # Step 4: Search the web using Tavily
    web_results = search_web(search_query)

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

    try:
        mo_result = analyze_market_opportunity(
            extracted_details=extracted_with_text,
            existing_web_results=web_results,
        )

        market_opportunity = mo_result.model_dump()
        market_opportunity_status = mo_result.status

        _persist_market_opportunity(
            db=db,
            idea_id=new_idea.id,
            status=market_opportunity_status,
            result_dict=market_opportunity,
        )

    except InvalidIdeaInputError as exc:
        market_opportunity_error = str(exc)
        logger.warning(
            "Market opportunity skipped due to incomplete extracted idea: %s",
            exc,
        )

        _persist_market_opportunity(
            db=db,
            idea_id=new_idea.id,
            status="error",
            error_message=market_opportunity_error,
        )

    except (
        MarketResearchUnavailableError,
        MarketAnalysisGenerationError,
    ) as exc:
        market_opportunity_error = str(exc)
        logger.error("Market opportunity agent error: %s", exc)

        _persist_market_opportunity(
            db=db,
            idea_id=new_idea.id,
            status="error",
            error_message=market_opportunity_error,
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
            idea_id=new_idea.id,
            status="error",
            error_message=market_opportunity_error,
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

    # Step 8: SWOT and Risk Analysis Agent
    # Its failure does not fail the entire idea submission.
    swot_risk_analysis = None
    swot_risk_analysis_status = "error"
    swot_risk_analysis_error = None

    available_sources = []
    if isinstance(market_opportunity, dict):
        available_sources.extend(market_opportunity.get("sources") or [])
    if isinstance(competitor_analysis, dict):
        available_sources.extend(competitor_analysis.get("sources") or [])

    try:
        swot_result = analyze_swot_risk(
            extracted_details=extracted_with_text,
            market_opportunity=market_opportunity,
            competitor_analysis=competitor_analysis,
            existing_sources=available_sources,
            existing_web_results=web_results,
        )

        swot_risk_analysis = swot_result.model_dump()
        swot_risk_analysis_status = swot_result.status

    except InvalidSwotInputError as exc:
        swot_risk_analysis_error = str(exc)
        logger.warning(
            "SWOT and risk analysis skipped due to incomplete extracted idea: %s",
            exc,
        )

    except (
        SwotResearchUnavailableError,
        SwotAnalysisGenerationError,
    ) as exc:
        swot_risk_analysis_error = str(exc)
        logger.error("SWOT and risk analysis agent error: %s", exc)

    except Exception as exc:
        swot_risk_analysis_error = (
            "SWOT and risk analysis encountered an unexpected error."
        )
        logger.error(
            "Unexpected SWOT and risk analysis failure (%s)",
            type(exc).__name__,
        )

    # Step 9: Return complete response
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
            _persist_market_opportunity(
                db=db,
                idea_id=payload.idea_id,
                status=mo_result.status,
                result_dict=result_dict,
            )

    return MarketOpportunityResponse(
        message="Market opportunity analysis completed successfully!",
        idea_id=payload.idea_id,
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


# API 1d: Run SWOT and risk analysis independently
# Keep this endpoint before GET /{idea_id}.
@router.post(
    "/swot-risk-analysis",
    response_model=SwotRiskAnalysisResponse,
)
def run_swot_risk_analysis(payload: SwotRiskAnalysisRequest):
    try:
        swot_result = analyze_swot_risk(
            extracted_details=payload.extracted_details,
            market_opportunity=payload.market_opportunity,
            competitor_analysis=payload.competitor_analysis,
            existing_sources=payload.existing_sources,
            existing_web_results=payload.existing_web_results,
        )

    except InvalidSwotInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except (
        SwotResearchUnavailableError,
        SwotAnalysisGenerationError,
    ) as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    except Exception as exc:
        logger.error(
            "Unexpected swot-risk-analysis endpoint failure (%s)",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=502,
            detail="SWOT and risk analysis failed unexpectedly.",
        )

    return SwotRiskAnalysisResponse(
        message="SWOT and risk analysis completed successfully!",
        idea_id=payload.idea_id,
        swot_risk_analysis_status=swot_result.status,
        swot_risk_analysis=swot_result,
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


# API 3: Retrieve a single idea using its ID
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

    latest_mo = (
        db.query(MarketOpportunityAnalysis)
        .filter(MarketOpportunityAnalysis.idea_id == idea_id)
        .order_by(MarketOpportunityAnalysis.id.desc())
        .first()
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