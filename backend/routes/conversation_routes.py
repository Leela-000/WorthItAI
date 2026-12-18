import json
import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Idea, MarketOpportunityAnalysis
from schemas import ConversationRequest, ConversationResponse
from agents.conversational_advisor import (
    AdvisorConfigurationError,
    AdvisorInputError,
    AdvisorRequestError,
    ConversationMemory,
    conversational_advisor,
    safe_error_message,
)


router = APIRouter()
conversation_memory = ConversationMemory()
logger = logging.getLogger(__name__)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _idea_research_context(
    db: Session,
    idea_id: int,
    supplied_context: dict | None,
) -> dict:
    idea = db.query(Idea).filter(Idea.id == idea_id).first()
    context = dict(supplied_context or {})

    if idea is None:
        raise HTTPException(status_code=404, detail="Startup idea not found.")

    if idea:
        context.setdefault("startup_idea", {
            "startup_name": idea.startup_name,
            "industry": idea.industry,
            "problem": idea.problem,
            "solution": idea.solution,
            "target_audience": idea.target_audience,
            "summary": idea.summary,
            "idea_text": idea.idea_text,
        })

        latest_market_opportunity = (
            db.query(MarketOpportunityAnalysis)
            .filter(MarketOpportunityAnalysis.idea_id == idea_id)
            .order_by(MarketOpportunityAnalysis.id.desc())
            .first()
        )
        if latest_market_opportunity and latest_market_opportunity.result_json:
            try:
                context.setdefault(
                    "market_opportunity",
                    json.loads(latest_market_opportunity.result_json),
                )
            except json.JSONDecodeError:
                pass

    return context


@router.post("/advisor", response_model=ConversationResponse)
def ask_conversational_advisor(
    request: ConversationRequest,
    db: Session = Depends(get_db),
):
    if not request.question.strip():
        raise HTTPException(
            status_code=422,
            detail="Please provide a valid, non-empty question.",
        )

    owner = (request.user_id or "anonymous").strip() or "anonymous"
    idea = str(request.idea_id) if request.idea_id is not None else "unspecified"

    if request.idea_id is not None:
        context = _idea_research_context(
            db=db,
            idea_id=request.idea_id,
            supplied_context=request.research_context,
        )
    else:
        context = dict(request.research_context or {})

    if request.startup_idea:
        context.setdefault("startup_idea", request.startup_idea)

    session_id = request.session_id or conversation_memory.new_session_id()
    history = conversation_memory.get(owner, idea, session_id)

    if request.conversation_history:
        history.extend(
            message.model_dump()
            for message in request.conversation_history
        )
    history = history[-10:]

    try:
        result = conversational_advisor(
            question=request.question,
            research_context=context,
            conversation_history=history,
        )
    except AdvisorInputError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AdvisorConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except AdvisorRequestError as exc:
        status_code = exc.status_code or 502
        if status_code < 400 or status_code > 599:
            status_code = 502
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
    except Exception as exc:
        logger.error(
            "Unexpected conversational advisor failure: exception_type=%s error=%s",
            type(exc).__name__,
            safe_error_message(str(exc)),
        )
        raise HTTPException(
            status_code=500,
            detail="Conversational Advisor encountered an unexpected internal error.",
        ) from exc

    conversation_memory.append(
        owner,
        idea,
        session_id,
        [
            {"role": "user", "content": request.question.strip()},
            {"role": "assistant", "content": result["answer"]},
        ],
    )

    return {
        **result,
        "session_id": session_id,
    }
