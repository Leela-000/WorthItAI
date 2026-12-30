import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from agents.report_generation_agent import (
    InvalidReportInputError,
    generate_validation_report,
)
from database import SessionLocal as MainSessionLocal
from gtm_module.database import SessionLocal as GTMSessionLocal
from gtm_module.models import GTMStrategy
from models import (
    CompetitorAnalysis,
    Idea,
    MarketOpportunityAnalysis,
    SwotRiskAnalysis,
)
from mvp_module.database import SessionLocal as MVPSessionLocal
from mvp_module.models import MVPRecommendation

from .database import get_db
from .models import ValidationReport
from .pdf_generator import (
    GENERATED_REPORTS_DIR,
    render_validation_report_pdf,
    save_report_pdf,
)
from .schemas import (
    ReportGenerateRequest,
    ReportGenerateResponse,
    StructuredValidationReport,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/reports",
    tags=["Validation Reports"],
)


def _read_json_safely(raw: Optional[str]) -> Optional[Dict[str, Any]]:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def _load_saved_idea_bundle(idea_id: int) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """
    Read existing saved agent outputs across WorthIt AI databases WITHOUT
    rerunning any agent.
    """
    bundle: Dict[str, Any] = {}
    extracted: Optional[Dict[str, Any]] = None

    with MainSessionLocal() as db:
        idea = db.query(Idea).filter(Idea.id == idea_id).first()
        if not idea:
            return None, bundle
        extracted = {
            "startup_name": idea.startup_name,
            "industry": idea.industry,
            "problem": idea.problem,
            "solution": idea.solution,
            "target_audience": idea.target_audience,
            "summary": idea.summary,
            "idea_text": idea.idea_text,
        }

        mo = (
            db.query(MarketOpportunityAnalysis)
            .filter(MarketOpportunityAnalysis.idea_id == idea_id)
            .order_by(MarketOpportunityAnalysis.id.desc())
            .first()
        )
        if mo:
            bundle["market_opportunity"] = _read_json_safely(mo.result_json)
            bundle["market_opportunity_status"] = mo.status
            bundle["market_opportunity_error"] = mo.error_message

        comp = (
            db.query(CompetitorAnalysis)
            .filter(CompetitorAnalysis.idea_id == idea_id)
            .order_by(CompetitorAnalysis.id.desc())
            .first()
        )
        if comp:
            bundle["competitor_analysis"] = _read_json_safely(comp.result_json)
            bundle["competitor_analysis_status"] = comp.status
            bundle["competitor_analysis_error"] = comp.error_message

        swot = (
            db.query(SwotRiskAnalysis)
            .filter(SwotRiskAnalysis.idea_id == idea_id)
            .order_by(SwotRiskAnalysis.id.desc())
            .first()
        )
        if swot:
            bundle["swot_risk_analysis"] = _read_json_safely(swot.result_json)
            bundle["swot_risk_analysis_status"] = swot.status
            bundle["swot_risk_analysis_error"] = swot.error_message

    startup_name = (extracted.get("startup_name") or "").strip()
    if startup_name:
        try:
            with MVPSessionLocal() as mvp_db:
                mvp_rec = (
                    mvp_db.query(MVPRecommendation)
                    .filter(MVPRecommendation.startup_name.ilike(startup_name))
                    .order_by(MVPRecommendation.id.desc())
                    .first()
                )
                if mvp_rec and isinstance(mvp_rec.recommendation_result, dict):
                    bundle["mvp_recommendation"] = mvp_rec.recommendation_result
        except Exception as exc:
            logger.warning("Could not read saved MVP recommendation: %s", type(exc).__name__)

    try:
        with GTMSessionLocal() as gtm_db:
            gtm_rec = (
                gtm_db.query(GTMStrategy)
                .filter(GTMStrategy.idea_id == idea_id)
                .order_by(GTMStrategy.id.desc())
                .first()
            )
            if not gtm_rec and startup_name:
                gtm_rec = (
                    gtm_db.query(GTMStrategy)
                    .filter(GTMStrategy.startup_name.ilike(startup_name))
                    .order_by(GTMStrategy.id.desc())
                    .first()
                )
            if gtm_rec and isinstance(gtm_rec.strategy_result, dict):
                bundle["gtm_strategy"] = gtm_rec.strategy_result
    except Exception as exc:
        logger.warning("Could not read saved GTM strategy: %s", type(exc).__name__)

    return extracted, bundle


def _safe_download_filename(startup_name: Optional[str], report_id: int) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", startup_name or "startup").strip("_").lower()[:40] or "startup"
    return f"WorthItAI_Validation_Report_{slug}_{report_id}.pdf"


@router.post("/generate", response_model=ReportGenerateResponse)
def generate_report_endpoint(
    request: ReportGenerateRequest,
    db: Session = Depends(get_db),
):
    """
    Generate a structured startup validation report and downloadable color PDF
    from existing saved or supplied agent outputs (never reruns existing agents).
    """
    saved_extracted: Optional[Dict[str, Any]] = None
    saved_bundle: Dict[str, Any] = {}

    if request.idea_id is not None:
        saved_extracted, saved_bundle = _load_saved_idea_bundle(request.idea_id)
        if saved_extracted is None and not request.extracted_details:
            raise HTTPException(status_code=404, detail="Idea not found.")

    extracted = request.extracted_details or saved_extracted
    if saved_extracted and request.extracted_details:
        merged = dict(saved_extracted)
        for k, v in request.extracted_details.items():
            if v is not None and (not isinstance(v, str) or v.strip()):
                merged[k] = v
        extracted = merged

    def _pick(req_val, key: str):
        return req_val if req_val is not None else saved_bundle.get(key)

    try:
        report = generate_validation_report(
            extracted_details=extracted,
            market_opportunity=_pick(request.market_opportunity, "market_opportunity"),
            market_opportunity_status=_pick(request.market_opportunity_status, "market_opportunity_status"),
            market_opportunity_error=_pick(request.market_opportunity_error, "market_opportunity_error"),
            competitor_analysis=_pick(request.competitor_analysis, "competitor_analysis"),
            competitor_analysis_status=_pick(request.competitor_analysis_status, "competitor_analysis_status"),
            competitor_analysis_error=_pick(request.competitor_analysis_error, "competitor_analysis_error"),
            swot_risk_analysis=_pick(request.swot_risk_analysis, "swot_risk_analysis"),
            swot_risk_analysis_status=_pick(request.swot_risk_analysis_status, "swot_risk_analysis_status"),
            swot_risk_analysis_error=_pick(request.swot_risk_analysis_error, "swot_risk_analysis_error"),
            mvp_recommendation=_pick(request.mvp_recommendation, "mvp_recommendation"),
            gtm_strategy=_pick(request.gtm_strategy, "gtm_strategy"),
            web_search_results=request.web_search_results,
        )
    except InvalidReportInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception:
        logger.exception("Failed to assemble structured validation report.")
        raise HTTPException(
            status_code=500,
            detail="Unable to generate the validation report right now. Please try again later.",
        )

    report_dict = report.model_dump(mode="json")

    try:
        record = ValidationReport(
            idea_id=request.idea_id,
            startup_name=report.startup_name,
            industry=report.industry,
            status=report.status,
            report_data=report_dict,
        )
        db.add(record)
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        logger.exception("Failed to persist validation report metadata.")
        raise HTTPException(
            status_code=500,
            detail="Validation report could not be saved. Please try again.",
        )

    try:
        pdf_bytes = render_validation_report_pdf(report)
        filename = save_report_pdf(record.id, report.startup_name, pdf_bytes)
        record.pdf_filename = filename
        db.commit()
        db.refresh(record)
    except Exception:
        logger.exception("Failed to render PDF for report %s.", record.id)
        record.error_message = "PDF rendering failed."
        db.commit()
        raise HTTPException(
            status_code=500,
            detail="Report content was prepared, but PDF generation failed. Please try again.",
        )

    return ReportGenerateResponse(
        message="Startup validation report generated successfully.",
        report_id=record.id,
        idea_id=record.idea_id,
        startup_name=report.startup_name,
        industry=report.industry,
        status=report.status,
        generated_at=report.generated_at,
        pdf_download_url=f"/api/reports/{record.id}/pdf",
        report=report,
    )


@router.get("/idea/{idea_id}")
def get_latest_report_for_idea(idea_id: int, db: Session = Depends(get_db)):
    record = (
        db.query(ValidationReport)
        .filter(ValidationReport.idea_id == idea_id)
        .order_by(ValidationReport.id.desc())
        .first()
    )
    if not record:
        raise HTTPException(status_code=404, detail="No validation report found for this idea.")
    return {
        "report_id": record.id,
        "idea_id": record.idea_id,
        "startup_name": record.startup_name,
        "industry": record.industry,
        "status": record.status,
        "generated_at": (record.report_data or {}).get("generated_at"),
        "pdf_download_url": f"/api/reports/{record.id}/pdf",
        "report": record.report_data,
        "created_at": record.created_at,
    }


@router.get("/{report_id}")
def get_report_by_id(report_id: int, db: Session = Depends(get_db)):
    record = db.query(ValidationReport).filter(ValidationReport.id == report_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Validation report not found.")
    return {
        "report_id": record.id,
        "idea_id": record.idea_id,
        "startup_name": record.startup_name,
        "industry": record.industry,
        "status": record.status,
        "generated_at": (record.report_data or {}).get("generated_at"),
        "pdf_download_url": f"/api/reports/{record.id}/pdf",
        "report": record.report_data,
        "created_at": record.created_at,
    }


@router.get("/{report_id}/pdf")
def download_report_pdf(report_id: int, db: Session = Depends(get_db)):
    record = db.query(ValidationReport).filter(ValidationReport.id == report_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Validation report not found.")

    dl_name = _safe_download_filename(record.startup_name, record.id)

    if record.pdf_filename:
        pdf_path = GENERATED_REPORTS_DIR / Path(record.pdf_filename).name
        if pdf_path.is_file():
            return FileResponse(
                path=str(pdf_path),
                media_type="application/pdf",
                filename=dl_name,
            )

    # Regenerate from exact saved report_data if PDF file is missing on disk
    try:
        report = StructuredValidationReport.model_validate(record.report_data)
        pdf_bytes = render_validation_report_pdf(report)
        filename = save_report_pdf(record.id, report.startup_name, pdf_bytes)
        record.pdf_filename = filename
        db.commit()
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{dl_name}"'},
        )
    except Exception:
        logger.exception("Failed to regenerate PDF for report %s.", report_id)
        raise HTTPException(
            status_code=500,
            detail="Unable to prepare the PDF download right now.",
        )
