"""
Color PDF generator for WorthIt AI Startup Validation Reports.

Uses ReportLab (Platypus) + Matplotlib (Agg backend) to render a clean,
modern, color-coded A4 PDF directly from a StructuredValidationReport so
the PDF always matches the exact data shown in the application.
"""

from io import BytesIO
from pathlib import Path
import re
from typing import List, Optional
from xml.sax.saxutils import escape

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.pdfgen import canvas  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    Image,
    KeepTogether,
    NextPageTemplate,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from report_module.schemas import ReportChartSpec, StructuredValidationReport

# WorthIt AI signature color palette
NAVY = colors.HexColor("#0F2537")
NAVY_LIGHT = colors.HexColor("#1C3B54")
TEAL = colors.HexColor("#0F766E")
TEAL_BRIGHT = colors.HexColor("#14B8A6")
TEAL_PALE = colors.HexColor("#F0FDFA")
TEAL_BORDER = colors.HexColor("#99E6DC")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
BORDER = colors.HexColor("#CBD5E1")
SURFACE_ALT = colors.HexColor("#F8FAFC")
SUCCESS = colors.HexColor("#15803D")
SUCCESS_BG = colors.HexColor("#DCFCE7")
AMBER = colors.HexColor("#B45309")
AMBER_BG = colors.HexColor("#FEF3C7")
INFO = colors.HexColor("#1D4ED8")
INFO_BG = colors.HexColor("#DBEAFE")
ERROR = colors.HexColor("#B91C1C")
ERROR_BG = colors.HexColor("#FEE2E2")
WHITE = colors.white

PAGE_W, PAGE_H = A4
MARGIN_X = 16 * mm
MARGIN_TOP = 21 * mm
MARGIN_BOTTOM = 19 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_X
SECTION_MIN_HEIGHT = 72 * mm
SECTION_GAP = 22

GENERATED_REPORTS_DIR = Path(__file__).resolve().parents[1] / "generated_reports"

_PDF_SAFE_MAP = str.maketrans(
    {
        "\u202f": " ",
        "\u00a0": " ",
        "\u2009": " ",
        "\u200b": "",
        "\u2010": "-",
        "\u2011": "-",
        "\u2012": "-",
        "\u2013": "-",
        "\u2014": " - ",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "-",
        "\u2026": "...",
        "\u20b9": "INR ",
    }
)


def _pdf_text(value: object) -> str:
    if value is None:
        return ""
    cleaned = str(value).translate(_PDF_SAFE_MAP)
    cleaned = re.sub(r"[^\x09\x0A\x0D\x20-\x7E\xA1-\xFF]", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _safe_p(value: object, style: ParagraphStyle) -> Paragraph:
    return Paragraph(escape(_pdf_text(value)), style)


class NumberedCanvas(canvas.Canvas):
    """Two-pass canvas adding 'Page X of Y' and consistent color running headers/footers."""

    def __init__(self, *args, startup_name: str = "Startup Idea", generated_at: str = "", **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []
        self._startup_name = _pdf_text(startup_name)[:65]
        self._generated_at = _pdf_text(generated_at)

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            if self._pageNumber > 1:
                self._draw_header_footer(total_pages)
            super().showPage()
        super().save()

    def _draw_header_footer(self, total_pages: int):
        self.saveState()
        # Running top accent line + header
        self.setStrokeColor(TEAL)
        self.setLineWidth(1.0)
        self.line(MARGIN_X, PAGE_H - 13 * mm, PAGE_W - MARGIN_X, PAGE_H - 13 * mm)
        self.setFont("Helvetica-Bold", 8)
        self.setFillColor(NAVY)
        self.drawString(MARGIN_X, PAGE_H - 11.2 * mm, "WORTHIT AI  |  STARTUP VALIDATION REPORT")
        self.setFont("Helvetica", 8)
        self.setFillColor(MUTED)
        self.drawRightString(PAGE_W - MARGIN_X, PAGE_H - 11.2 * mm, self._startup_name)

        # Footer rule + text
        self.setStrokeColor(BORDER)
        self.setLineWidth(0.6)
        self.line(MARGIN_X, 12.5 * mm, PAGE_W - MARGIN_X, 12.5 * mm)
        self.setFont("Helvetica", 7.5)
        self.setFillColor(MUTED)
        self.drawString(MARGIN_X, 8.8 * mm, f"Generated {self._generated_at}  |  Evidence-Based Analysis")
        self.setFont("Helvetica-Bold", 7.5)
        self.setFillColor(NAVY)
        self.drawRightString(PAGE_W - MARGIN_X, 8.8 * mm, f"Page {self._pageNumber} of {total_pages}")
        self.restoreState()


def _build_styles():
    base = getSampleStyleSheet()
    return {
        "eyebrow": ParagraphStyle(
            "eyebrow", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7.8, leading=10, textColor=TEAL, spaceBefore=2, spaceAfter=2,
            keepWithNext=True,
        ),
        "h1": ParagraphStyle(
            "h1", parent=base["Heading1"], fontName="Helvetica-Bold",
            fontSize=15, leading=19, textColor=NAVY, spaceBefore=1, spaceAfter=5,
            keepWithNext=True,
        ),
        "h2": ParagraphStyle(
            "h2", parent=base["Heading2"], fontName="Helvetica-Bold",
            fontSize=10.5, leading=14, textColor=NAVY, spaceBefore=11, spaceAfter=5,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "body", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.9, leading=13.4, textColor=SLATE, spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "small", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.7, leading=10.8, textColor=MUTED, spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "bullet", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.6, leading=12.4, textColor=SLATE, leftIndent=12, spaceAfter=3.5,
        ),
        "th": ParagraphStyle(
            "th", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=8.0, leading=10.6, textColor=WHITE, alignment=TA_LEFT,
        ),
        "td": ParagraphStyle(
            "td", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.8, leading=11.0, textColor=SLATE, alignment=TA_LEFT,
        ),
        "td_bold": ParagraphStyle(
            "td_bold", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=7.9, leading=11.0, textColor=NAVY, alignment=TA_LEFT,
        ),
        "link": ParagraphStyle(
            "link", parent=base["Normal"], fontName="Helvetica",
            fontSize=7.6, leading=10.8, textColor=TEAL, splitLongWords=True,
        ),
        "cover_tag": ParagraphStyle(
            "cover_tag", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=9, leading=11, textColor=TEAL_BRIGHT, spaceAfter=10,
        ),
        "cover_title": ParagraphStyle(
            "cover_title", parent=base["Normal"], fontName="Helvetica-Bold",
            fontSize=24, leading=29, textColor=WHITE, spaceAfter=8,
        ),
        "cover_sub": ParagraphStyle(
            "cover_sub", parent=base["Normal"], fontName="Helvetica",
            fontSize=11, leading=15, textColor=colors.HexColor("#CBD5E1"), spaceAfter=14,
        ),
        "notice": ParagraphStyle(
            "notice", parent=base["Normal"], fontName="Helvetica",
            fontSize=8.3, leading=11.4, textColor=AMBER,
        ),
    }


def _section_header(num: int, title: str, styles: dict, subtitle: Optional[str] = None, force_break: bool = False):
    """Add clear visual separation and keep heading attached to its opening content."""
    divider = Table(
        [[""]],
        colWidths=[CONTENT_W],
        rowHeights=[2.0],
        style=TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), TEAL),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]),
    )
    divider.keepWithNext = True
    spacer_after = Spacer(1, 8)
    spacer_after.keepWithNext = True

    prefix = [PageBreak()] if force_break else ([CondPageBreak(SECTION_MIN_HEIGHT)] if num > 1 else [])
    elems = [
        *prefix,
        Paragraph(f"SECTION {num:02d}", styles["eyebrow"]),
        Paragraph(escape(_pdf_text(title)), styles["h1"]),
        divider,
        spacer_after,
    ]
    if subtitle:
        sub_p = _safe_p(subtitle, styles["small"])
        sub_p.keepWithNext = True
        elems.append(sub_p)
        sub_sp = Spacer(1, 4)
        sub_sp.keepWithNext = True
        elems.append(sub_sp)
    return elems


def _callout_box(title: str, body: str, styles: dict, bg=TEAL_PALE, accent=TEAL):
    tbl = Table(
        [[Paragraph(f"<b>{escape(_pdf_text(title))}</b><br/>{escape(_pdf_text(body))}", styles["body"])]],
        colWidths=[CONTENT_W],
    )
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LINEBEFORE", (0, 0), (0, -1), 3.0, accent),
        ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 11),
        ("RIGHTPADDING", (0, 0), (-1, -1), 11),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    return tbl


def _styled_table(headers: List[str], rows: List[List], col_widths: List[float], styles: dict):
    data = [[Paragraph(escape(_pdf_text(h)), styles["th"]) for h in headers]]
    for row in rows:
        data.append([
            cell if isinstance(cell, Paragraph) else _safe_p(cell, styles["td"])
            for cell in row
        ])
    tbl = Table(data, colWidths=col_widths, repeatRows=1, splitByRow=1)
    tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, SURFACE_ALT]),
        ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6.5),
    ]))
    return tbl


def _wrap_chart_card(img: Image):
    """Frame charts with subtle border and generous vertical breathing room."""
    card = Table([[img]], colWidths=[CONTENT_W])
    card.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), WHITE),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    return KeepTogether([Spacer(1, 8), card, Spacer(1, 10)])


def _render_chart_image(spec: ReportChartSpec, width_mm: float = 172, height_mm: float = 64) -> Optional[Image]:
    if not spec.data:
        return None
    fig, ax = plt.subplots(figsize=(width_mm / 25.4, height_mm / 25.4), dpi=180)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    labels = [_pdf_text(d.label) for d in spec.data]
    values = [float(d.value) for d in spec.data]
    bar_colors = [d.color_hint or "#0F766E" for d in spec.data]

    if spec.chart_type == "horizontal_bar":
        y_pos = list(range(len(labels)))
        bars = ax.barh(y_pos, values, color=bar_colors, height=0.56, edgecolor="none")
        ax.set_yticks(y_pos)
        ax.set_yticklabels(labels, fontsize=8.2, color="#0F2537", fontweight="bold")
        ax.invert_yaxis()
        ax.set_xlabel(_pdf_text(spec.unit), fontsize=8, color="#475569")
        max_v = max(values) if values else 1.0
        ax.set_xlim(0, max_v * 1.28)
        for bar, datum in zip(bars, spec.data):
            ax.text(
                bar.get_width() + max_v * 0.02,
                bar.get_y() + bar.get_height() / 2,
                _pdf_text(datum.display_value),
                va="center",
                ha="left",
                fontsize=7.8,
                color="#0F2537",
                fontweight="bold",
            )
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")
        ax.grid(axis="x", linestyle="--", linewidth=0.5, color="#E2E8F0")
        ax.set_axisbelow(True)
    elif spec.chart_type == "pie":
        wedges, texts, autotexts = ax.pie(
            values,
            labels=None,
            colors=bar_colors,
            autopct=lambda pct: f"{int(round(pct * sum(values) / 100.0))}",
            startangle=90,
            wedgeprops={"linewidth": 1.2, "edgecolor": "white"},
            textprops={"color": "white", "fontsize": 8, "fontweight": "bold"},
        )
        ax.legend(
            wedges,
            [f"{lbl} ({d.display_value})" for lbl, d in zip(labels, spec.data)],
            loc="center left",
            bbox_to_anchor=(1.02, 0.5),
            frameon=False,
            fontsize=8,
        )
        ax.axis("equal")
    else:
        x_pos = list(range(len(labels)))
        bars = ax.bar(x_pos, values, color=bar_colors, width=0.52)
        ax.set_xticks(x_pos)
        ax.set_xticklabels(labels, fontsize=8.2, color="#0F2537", fontweight="bold")
        ax.set_ylabel(_pdf_text(spec.unit), fontsize=8, color="#475569")
        max_v = max(values) if values else 1.0
        ax.set_ylim(0, max_v * 1.28)
        for bar, datum in zip(bars, spec.data):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                bar.get_height() + max_v * 0.04,
                _pdf_text(datum.display_value),
                ha="center",
                va="bottom",
                fontsize=8,
                color="#0F2537",
                fontweight="bold",
            )
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color("#CBD5E1")
        ax.spines["bottom"].set_color("#CBD5E1")
        ax.grid(axis="y", linestyle="--", linewidth=0.5, color="#E2E8F0")
        ax.set_axisbelow(True)

    ax.set_title(_pdf_text(spec.title), fontsize=9.8, fontweight="bold", color="#0F2537", pad=8, loc="left")
    if spec.legend_note:
        fig.text(0.02, 0.01, _pdf_text(spec.legend_note), fontsize=6.6, color="#64748B", style="italic")

    plt.tight_layout(rect=[0, 0.04, 1, 1])
    buf = BytesIO()
    fig.savefig(buf, format="png", dpi=180, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    scale = min((CONTENT_W - 6 * mm) / img.imageWidth, (height_mm * mm) / img.imageHeight)
    img.drawWidth = img.imageWidth * scale
    img.drawHeight = img.imageHeight * scale
    img.hAlign = "CENTER"
    return img


def _draw_cover_bg(canv: canvas.Canvas, doc):
    canv.saveState()
    # Full deep-navy top hero band (upper half of page so modules table sits cleanly on white)
    hero_bottom = PAGE_H * 0.515
    canv.setFillColor(NAVY)
    canv.rect(0, hero_bottom, PAGE_W, PAGE_H - hero_bottom, stroke=0, fill=1)
    # Subtle accent block on right side of hero
    canv.setFillColor(NAVY_LIGHT)
    canv.rect(PAGE_W - 42 * mm, hero_bottom, 42 * mm, PAGE_H - hero_bottom, stroke=0, fill=1)
    # Teal geometric accent stripe
    canv.setFillColor(TEAL)
    canv.rect(0, hero_bottom - 4.5 * mm, PAGE_W, 4.5 * mm, stroke=0, fill=1)
    canv.setFillColor(TEAL_BRIGHT)
    canv.rect(MARGIN_X, PAGE_H - 28 * mm, 26 * mm, 2.5, stroke=0, fill=1)
    # Bottom clean footer
    canv.setFont("Helvetica", 8)
    canv.setFillColor(MUTED)
    canv.drawString(MARGIN_X, 12 * mm, "WorthIt AI  -  AI Startup Idea Validation Platform")
    canv.restoreState()


def _status_color(status: str):
    s = status.lower()
    if s == "completed":
        return SUCCESS, SUCCESS_BG
    if s in ("partial", "insufficient_data", "rate_limited"):
        return AMBER, AMBER_BG
    if s == "unavailable":
        return MUTED, SURFACE_ALT
    return ERROR, ERROR_BG


def _display_module_status(status: str) -> str:
    labels = {
        "completed": "Included",
        "partial": "Included (Partial)",
        "insufficient_data": "Limited Evidence",
        "unavailable": "Not Run Yet",
        "rate_limited": "AI Limit Reached",
        "error": "Needs Retry",
    }
    return labels.get((status or "").strip().lower(), (status or "Not Run").replace("_", " ").title())


def _display_report_status(status: str) -> str:
    return "FULL REPORT" if (status or "").strip().lower() == "completed" else "CONSOLIDATED"


def _chart_by_id(report: StructuredValidationReport, chart_id: str) -> Optional[ReportChartSpec]:
    return next((c for c in report.charts if c.chart_id == chart_id), None)


def render_validation_report_pdf(report: StructuredValidationReport) -> bytes:
    """Render StructuredValidationReport into color PDF bytes."""
    styles = _build_styles()
    buf = BytesIO()

    doc = BaseDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=MARGIN_X,
        rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP,
        bottomMargin=MARGIN_BOTTOM,
        title=f"Startup Validation Report - {_pdf_text(report.startup_name)}",
        author="WorthIt AI",
    )

    cover_frame = Frame(MARGIN_X, 20 * mm, CONTENT_W, PAGE_H - 52 * mm, id="cover")
    body_frame = Frame(MARGIN_X, MARGIN_BOTTOM, CONTENT_W, PAGE_H - MARGIN_TOP - MARGIN_BOTTOM, id="body")

    doc.addPageTemplates([
        PageTemplate(id="Cover", frames=[cover_frame], onPage=_draw_cover_bg),
        PageTemplate(id="Body", frames=[body_frame]),
    ])

    story = []

    # ==========================================================
    # COVER PAGE
    # ==========================================================
    story.append(Spacer(1, 14 * mm))
    story.append(Paragraph("WORTHIT AI  |  STARTUP VALIDATION REPORT", styles["cover_tag"]))
    story.append(Paragraph(escape(_pdf_text(report.startup_name)), styles["cover_title"]))
    story.append(
        Paragraph(
            escape(_pdf_text(report.executive_summary.short_description)),
            styles["cover_sub"],
        )
    )
    meta_tbl = Table(
        [[
            Paragraph(f"<b><font color='#5EEAD4'>INDUSTRY</font></b><br/><font color='#FFFFFF'>{escape(_pdf_text(report.industry))}</font>", styles["td"]),
            Paragraph(f"<b><font color='#5EEAD4'>GENERATED</font></b><br/><font color='#FFFFFF'>{escape(_pdf_text(report.generated_at))}</font>", styles["td"]),
            Paragraph(f"<b><font color='#5EEAD4'>COVERAGE</font></b><br/><font color='#FFFFFF'>{escape(_pdf_text(_display_report_status(report.status)))}</font>", styles["td"]),
            Paragraph(f"<b><font color='#5EEAD4'>SOURCES CITED</font></b><br/><font color='#FFFFFF'>{len(report.research_resources)}</font>", styles["td"]),
        ]],
        colWidths=[CONTENT_W * 0.30, CONTENT_W * 0.28, CONTENT_W * 0.22, CONTENT_W * 0.20],
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#17344A")),
        ("BOX", (0, 0), (-1, -1), 0.6, TEAL_BRIGHT),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.append(meta_tbl)
    story.append(Spacer(1, 56 * mm))

    # Module Coverage Snapshot on bottom white panel of cover page
    story.append(Paragraph("ANALYSIS COVERAGE SNAPSHOT", styles["eyebrow"]))
    story.append(
        Paragraph(
            "Reflects actual saved outputs from each agent. Missing or optional modules are flagged transparently with zero fabricated data.",
            styles["small"],
        )
    )
    story.append(Spacer(1, 2))
    mod_rows = []
    for m in report.module_statuses:
        fg, bg = _status_color(m.status)
        lbl = _display_module_status(m.status)
        mod_rows.append([
            Paragraph(f"<b>{escape(_pdf_text(m.module))}</b>", styles["td_bold"]),
            Paragraph(f"<b><font color='{fg.hexval()}'>{escape(lbl)}</font></b>", styles["td"]),
            _safe_p(m.note or "", styles["td"]),
        ])
    mod_tbl = Table(mod_rows, colWidths=[CONTENT_W * 0.31, CONTENT_W * 0.21, CONTENT_W * 0.48])
    ts = [
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]
    for i, m in enumerate(report.module_statuses):
        _, bg = _status_color(m.status)
        ts.append(("BACKGROUND", (1, i), (1, i), bg))
        ts.append(("BACKGROUND", (0, i), (0, i), SURFACE_ALT if i % 2 else WHITE))
        ts.append(("BACKGROUND", (2, i), (2, i), SURFACE_ALT if i % 2 else WHITE))
    mod_tbl.setStyle(TableStyle(ts))
    story.append(mod_tbl)

    story.append(NextPageTemplate("Body"))
    story.append(PageBreak())

    # ==========================================================
    # SECTION 1: EXECUTIVE SUMMARY
    # ==========================================================
    story.extend(_section_header(1, "Executive Summary", styles))
    es = report.executive_summary
    kv_rows = [
        [Paragraph("<b>Startup Idea</b>", styles["td_bold"]), _safe_p(es.startup_name, styles["td"])],
        [Paragraph("<b>Problem</b>", styles["td_bold"]), _safe_p(es.problem, styles["td"])],
        [Paragraph("<b>Proposed Solution</b>", styles["td_bold"]), _safe_p(es.solution, styles["td"])],
        [Paragraph("<b>Target Customers</b>", styles["td_bold"]), _safe_p(es.target_customers, styles["td"])],
        [Paragraph("<b>Market Opportunity</b>", styles["td_bold"]), _safe_p(es.main_market_opportunity, styles["td"])],
    ]
    story.append(_styled_table(["Dimension", "Summary"], kv_rows, [CONTENT_W * 0.25, CONTENT_W * 0.75], styles))
    story.append(Spacer(1, 6))

    two_col = Table(
        [[
            Paragraph(
                "<b>Key Findings</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in (es.key_findings or ["None recorded."])),
                styles["td"],
            ),
            Paragraph(
                "<b>Important Concerns</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in (es.important_concerns or ["None recorded."])),
                styles["td"],
            ),
        ]],
        colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5],
    )
    two_col.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL_PALE),
        ("BACKGROUND", (1, 0), (1, 0), AMBER_BG),
        ("LINEBEFORE", (0, 0), (0, 0), 2.5, TEAL),
        ("LINEBEFORE", (1, 0), (1, 0), 2.5, AMBER),
        ("BOX", (0, 0), (-1, -1), 0.4, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, WHITE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story.append(two_col)
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 2: STARTUP IDEA OVERVIEW
    # ==========================================================
    story.extend(_section_header(2, "Startup Idea Overview", styles))
    io = report.idea_overview
    story.append(_callout_box("Business Idea Summary", io.business_idea_summary, styles))
    story.append(Spacer(1, 8))
    story.append(
        _styled_table(
            ["Element", "Details"],
            [
                [Paragraph("<b>Industry</b>", styles["td_bold"]), _safe_p(io.industry, styles["td"])],
                [Paragraph("<b>Problem Statement</b>", styles["td_bold"]), _safe_p(io.problem_statement, styles["td"])],
                [Paragraph("<b>Proposed Solution</b>", styles["td_bold"]), _safe_p(io.proposed_solution, styles["td"])],
                [Paragraph("<b>Target Audience</b>", styles["td_bold"]), _safe_p(io.target_audience, styles["td"])],
                [Paragraph("<b>Value Proposition</b>", styles["td_bold"]), _safe_p(io.value_proposition, styles["td"])],
            ],
            [CONTENT_W * 0.25, CONTENT_W * 0.75],
            styles,
        )
    )
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 3: MARKET OPPORTUNITY
    # ==========================================================
    mo = report.market_opportunity
    story.extend(_section_header(3, "Market Opportunity", styles, force_break=True))
    if not mo.available:
        story.append(_callout_box("Unavailable Section", mo.unavailable_reason or "Market Opportunity data is not available.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        if mo.industry_and_overview:
            story.append(Paragraph(f"<b>Industry & Overview ({escape(_pdf_text(mo.geographic_scope or 'Global/Unspecified'))}):</b> {escape(_pdf_text(mo.industry_and_overview))}", styles["body"]))
        if mo.market_demand_summary:
            story.append(Paragraph(f"<b>Market Demand:</b> {escape(_pdf_text(mo.market_demand_summary))}", styles["body"]))
        if mo.market_size_rows:
            story.append(Paragraph("TAM, SAM & SOM Summary", styles["h2"]))
            ms_rows = []
            for r in mo.market_size_rows:
                show_est = r.estimation_type and r.estimation_type.lower() != r.evidence_status.lower()
                basis = r.evidence_status + (f" ({r.estimation_type})" if show_est else "")
                ms_rows.append([
                    Paragraph(f"<b>{escape(_pdf_text(r.tier))}</b>", styles["td_bold"]),
                    _safe_p(r.display_value, styles["td_bold"]),
                    _safe_p(basis, styles["td"]),
                    _safe_p(r.geographic_scope or "-", styles["td"]),
                    _safe_p(r.assumptions_or_note or "-", styles["td"]),
                ])
            story.append(
                _styled_table(
                    ["Tier", "Value", "Evidence Basis", "Scope", "Notes / Basis"],
                    ms_rows,
                    [CONTENT_W * 0.09, CONTENT_W * 0.16, CONTENT_W * 0.22, CONTENT_W * 0.13, CONTENT_W * 0.40],
                    styles,
                )
            )
            ms_chart = _chart_by_id(report, "market_size_comparison")
            if ms_chart:
                img = _render_chart_image(ms_chart, height_mm=56)
                if img:
                    story.append(_wrap_chart_card(img))

        if mo.recommended_segment_name:
            story.append(Spacer(1, 8))
            story.append(
                _callout_box(
                    f"Recommended Target Segment: {mo.recommended_segment_name}",
                    mo.recommended_segment_rationale or "Identified as the primary initial segment in Market Opportunity Analysis.",
                    styles,
                )
            )

        if mo.market_trends:
            story.append(Spacer(1, 6))
            story.append(Paragraph("Relevant Market Trends", styles["h2"]))
            trend_rows = [
                [
                    Paragraph(f"<b>{escape(_pdf_text(t.title))}</b>", styles["td_bold"]),
                    _safe_p(t.category, styles["td"]),
                    _safe_p(t.impact, styles["td"]),
                    _safe_p(t.description, styles["td"]),
                ]
                for t in mo.market_trends
            ]
            story.append(
                _styled_table(
                    ["Trend", "Category", "Impact", "Summary"],
                    trend_rows,
                    [CONTENT_W * 0.24, CONTENT_W * 0.17, CONTENT_W * 0.10, CONTENT_W * 0.49],
                    styles,
                )
            )
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 4: CUSTOMER SEGMENTATION
    # ==========================================================
    story.extend(_section_header(4, "Customer Segmentation", styles))
    if not report.segmentation_available:
        story.append(_callout_box("Unavailable Section", report.segmentation_note or "No customer segments recorded.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        seg_rows = []
        for s in report.customer_segmentation:
            seg_rows.append([
                Paragraph(f"<b>{escape(_pdf_text(s.segment_name))}</b>", styles["td_bold"]),
                _safe_p(s.characteristics, styles["td"]),
                _safe_p(s.customer_needs, styles["td"]),
                _safe_p(s.potential_demand, styles["td"]),
                Paragraph(f"<b><font color='#0F766E'>Recommended</font></b>" if s.is_recommended else "Alternative", styles["td"]),
            ])
        story.append(
            _styled_table(
                ["Segment", "Characteristics", "Key Needs", "Potential Demand", "Priority"],
                seg_rows,
                [CONTENT_W * 0.20, CONTENT_W * 0.25, CONTENT_W * 0.26, CONTENT_W * 0.16, CONTENT_W * 0.13],
                styles,
            )
        )
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 5: COMPETITOR ANALYSIS
    # ==========================================================
    comp = report.competitor_analysis
    story.extend(_section_header(5, "Competitor Analysis", styles, force_break=True))
    if not comp.available:
        story.append(_callout_box("Unavailable Section", comp.unavailable_reason or "Competitor analysis unavailable.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        if comp.competitors:
            c_rows = [
                [
                    Paragraph(f"<b>{escape(_pdf_text(c.name))}</b><br/><font color='#64748B'>{escape(_pdf_text(c.competitor_type))}</font>", styles["td"]),
                    _safe_p(c.product_or_service, styles["td"]),
                    _safe_p(c.target_audience, styles["td"]),
                    _safe_p("; ".join(c.strengths) or "Not reported", styles["td"]),
                    _safe_p("; ".join(c.weaknesses) or "Not reported", styles["td"]),
                ]
                for c in comp.competitors
            ]
            story.append(
                _styled_table(
                    ["Competitor", "Product / Service", "Target Audience", "Strengths", "Weaknesses"],
                    c_rows,
                    [CONTENT_W * 0.17, CONTENT_W * 0.25, CONTENT_W * 0.16, CONTENT_W * 0.21, CONTENT_W * 0.21],
                    styles,
                )
            )
        else:
            story.append(_safe_p("No verified competitors were identified from retrieved sources.", styles["body"]))

        comp_chart = _chart_by_id(report, "competitor_type_distribution")
        if comp_chart:
            img = _render_chart_image(comp_chart, height_mm=54)
            if img:
                story.append(_wrap_chart_card(img))

        if comp.market_gaps or comp.differentiation_opportunities:
            story.append(Spacer(1, 8))
            gap_tbl = Table(
                [[
                    Paragraph("<b>Observed Market Gaps</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(g))}" for g in (comp.market_gaps or ["None recorded."])), styles["td"]),
                    Paragraph("<b>Differentiation Opportunities</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(d))}" for d in (comp.differentiation_opportunities or ["None recorded."])), styles["td"]),
                ]],
                colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5],
            )
            gap_tbl.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), SURFACE_ALT),
                ("GRID", (0, 0), (-1, -1), 0.45, BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 9),
                ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]))
            story.append(KeepTogether([gap_tbl]))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 6: SWOT ANALYSIS
    # ==========================================================
    swot = report.swot_analysis
    story.extend(_section_header(6, "SWOT Analysis", styles))
    if not swot.available:
        bg, acc = (ERROR_BG, ERROR) if swot.status == "rate_limited" else (AMBER_BG, AMBER)
        story.append(_callout_box("SWOT Analysis Unavailable", swot.unavailable_reason or "SWOT analysis is not available.", styles, bg=bg, accent=acc))
    else:
        def _fmt_quad(title: str, bullets, hex_color: str):
            lines = [f"<b><font color='{hex_color}'>{title}</font></b>"]
            if bullets:
                for b in bullets:
                    lines.append(f"- {escape(_pdf_text(b.text))}")
            else:
                lines.append("<i>No grounded items recorded.</i>")
            return Paragraph("<br/>".join(lines), styles["td"])

        swot_tbl = Table(
            [
                [_fmt_quad("STRENGTHS", swot.strengths, "#15803D"), _fmt_quad("WEAKNESSES", swot.weaknesses, "#B45309")],
                [_fmt_quad("OPPORTUNITIES", swot.opportunities, "#1D4ED8"), _fmt_quad("THREATS", swot.threats, "#B91C1C")],
            ],
            colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5],
        )
        swot_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), SUCCESS_BG),
            ("BACKGROUND", (1, 0), (1, 0), AMBER_BG),
            ("BACKGROUND", (0, 1), (0, 1), INFO_BG),
            ("BACKGROUND", (1, 1), (1, 1), ERROR_BG),
            ("LINEABOVE", (0, 0), (0, 0), 2.5, SUCCESS),
            ("LINEABOVE", (1, 0), (1, 0), 2.5, AMBER),
            ("LINEABOVE", (0, 1), (0, 1), 2.5, INFO),
            ("LINEABOVE", (1, 1), (1, 1), 2.5, ERROR),
            ("GRID", (0, 0), (-1, -1), 3.0, WHITE),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ]))
        story.append(KeepTogether([swot_tbl]))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 7: RISK ANALYSIS
    # ==========================================================
    story.extend(_section_header(7, "Risk Analysis", styles))
    if not report.risk_available:
        story.append(_callout_box("Risk Data Unavailable", report.risk_note or "No structured risks available.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        r_rows = []
        for r in report.risk_analysis:
            sev_txt = r.severity or "Not rated"
            sev_color = "#B91C1C" if sev_txt == "High" else ("#B45309" if sev_txt == "Medium" else "#15803D")
            r_rows.append([
                _safe_p(r.risk, styles["td_bold"]),
                _safe_p(r.category, styles["td"]),
                Paragraph(f"<b><font color='{sev_color}'>{escape(_pdf_text(sev_txt))}</font></b>", styles["td"]),
                _safe_p(r.impact or "Not rated", styles["td"]),
                _safe_p(r.mitigation, styles["td"]),
            ])
        story.append(
            _styled_table(
                ["Risk", "Category", "Severity", "Impact", "Suggested Mitigation"],
                r_rows,
                [CONTENT_W * 0.25, CONTENT_W * 0.13, CONTENT_W * 0.11, CONTENT_W * 0.10, CONTENT_W * 0.41],
                styles,
            )
        )
        risk_chart = _chart_by_id(report, "risk_severity_breakdown")
        if risk_chart:
            img = _render_chart_image(risk_chart, height_mm=52)
            if img:
                story.append(_wrap_chart_card(img))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 8: MVP RECOMMENDATIONS
    # ==========================================================
    mvp = report.mvp_recommendations
    story.extend(_section_header(8, "MVP Recommendations", styles))
    if not mvp.available:
        story.append(_callout_box("MVP Recommendations Unavailable", mvp.unavailable_reason or "No MVP recommendations generated yet.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        if mvp.mvp_objective:
            story.append(Paragraph(f"<b>MVP Objective:</b> {escape(_pdf_text(mvp.mvp_objective))}", styles["body"]))
        m_rows = [
            [
                _safe_p(f.feature, styles["td_bold"]),
                _safe_p(f.purpose, styles["td"]),
                Paragraph(f"<b>{escape(_pdf_text(f.priority))}</b>", styles["td"]),
                _safe_p(f.why_it_matters, styles["td"]),
            ]
            for f in mvp.features
        ]
        story.append(
            _styled_table(
                ["Feature", "Purpose", "Priority", "Why It Matters"],
                m_rows,
                [CONTENT_W * 0.22, CONTENT_W * 0.30, CONTENT_W * 0.14, CONTENT_W * 0.34],
                styles,
            )
        )
        mvp_chart = _chart_by_id(report, "mvp_priority_breakdown")
        if mvp_chart:
            img = _render_chart_image(mvp_chart, height_mm=52)
            if img:
                story.append(_wrap_chart_card(img))
        if mvp.excluded_features:
            story.append(Paragraph("Deferred / Excluded from MVP", styles["h2"]))
            for ex in mvp.excluded_features:
                story.append(Paragraph(f"- {escape(_pdf_text(ex))}", styles["bullet"]))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 9: GO-TO-MARKET STRATEGY
    # ==========================================================
    gtm = report.go_to_market
    story.extend(_section_header(9, "Go-To-Market Strategy", styles))
    if not gtm.available:
        story.append(_callout_box("Go-To-Market Unavailable", gtm.unavailable_reason or "No GTM strategy generated yet.", styles, bg=AMBER_BG, accent=AMBER))
    else:
        if gtm.market_positioning:
            story.append(_callout_box("Market Positioning", gtm.market_positioning, styles))
            story.append(Spacer(1, 8))
        if gtm.target_customers:
            story.append(Paragraph(f"<b>Initial Target Customers:</b> {escape(_pdf_text(gtm.target_customers))}", styles["body"]))
        if gtm.channels:
            story.append(Paragraph("Recommended Marketing & Acquisition Channels", styles["h2"]))
            ch_rows = [
                [
                    _safe_p(ch.channel, styles["td_bold"]),
                    _safe_p(ch.target_audience, styles["td"]),
                    _safe_p(ch.approach, styles["td"]),
                    _safe_p(f"{ch.priority or '-'} / {ch.cost_level or '-'}", styles["td"]),
                ]
                for ch in gtm.channels
            ]
            story.append(
                _styled_table(
                    ["Channel", "Target Audience", "Approach", "Priority / Cost"],
                    ch_rows,
                    [CONTENT_W * 0.21, CONTENT_W * 0.20, CONTENT_W * 0.43, CONTENT_W * 0.16],
                    styles,
                )
            )
        if gtm.launch_phases:
            story.append(Spacer(1, 6))
            story.append(Paragraph("Launch Approach & Roadmap", styles["h2"]))
            lp_rows = [
                [
                    _safe_p(p.phase, styles["td_bold"]),
                    _safe_p(p.timeline, styles["td"]),
                    _safe_p("; ".join(p.objectives) or "-", styles["td"]),
                ]
                for p in gtm.launch_phases
            ]
            story.append(_styled_table(["Phase", "Timeline", "Key Objectives"], lp_rows, [CONTENT_W * 0.20, CONTENT_W * 0.18, CONTENT_W * 0.62], styles))
        if gtm.early_customer_acquisition:
            story.append(Spacer(1, 4))
            story.append(Paragraph("Early Customer Acquisition", styles["h2"]))
            for item in gtm.early_customer_acquisition:
                story.append(Paragraph(f"- {escape(_pdf_text(item))}", styles["bullet"]))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 10: FINAL ASSESSMENT
    # ==========================================================
    fa = report.final_assessment
    story.extend(_section_header(10, "Final Assessment", styles))
    assess_tbl = Table(
        [
            [
                Paragraph("<b>Main Opportunities</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in fa.main_opportunities), styles["td"]),
                Paragraph("<b>Main Challenges</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in fa.main_challenges), styles["td"]),
            ],
            [
                Paragraph("<b>Important Risks</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in fa.important_risks), styles["td"]),
                Paragraph("<b>Recommended Next Steps</b><br/>" + "<br/>".join(f"- {escape(_pdf_text(x))}" for x in fa.recommended_next_steps), styles["td"]),
            ],
        ],
        colWidths=[CONTENT_W * 0.5, CONTENT_W * 0.5],
    )
    assess_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL_PALE),
        ("BACKGROUND", (1, 0), (1, 0), AMBER_BG),
        ("BACKGROUND", (0, 1), (0, 1), ERROR_BG),
        ("BACKGROUND", (1, 1), (1, 1), INFO_BG),
        ("GRID", (0, 0), (-1, -1), 2.5, WHITE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))
    story.append(KeepTogether([assess_tbl, Spacer(1, 8), _safe_p(fa.disclaimer, styles["small"])]))
    story.append(Spacer(1, SECTION_GAP))

    # ==========================================================
    # SECTION 11: RESEARCH RESOURCES
    # ==========================================================
    story.extend(
        _section_header(
            11,
            "Research Resources",
            styles,
            subtitle="Deduplicated external sources retrieved and cited by completed analysis modules.",
            force_break=True,
        )
    )
    if not report.research_resources:
        story.append(
            _callout_box(
                "No External Sources Recorded",
                "No verified research URLs were available across the completed analysis outputs.",
                styles,
                bg=SURFACE_ALT,
                accent=MUTED,
            )
        )
    else:
        res_rows = []
        for idx, src in enumerate(report.research_resources, start=1):
            url_esc = escape(src.url, {'"': "&quot;"})
            url_display = _pdf_text(src.url if len(src.url) <= 68 else src.url[:65] + "...")
            link_p = Paragraph(
                f"<b>{idx}. {escape(_pdf_text(src.title))}</b><br/>"
                f"<a href=\"{url_esc}\" color=\"#0F766E\">{escape(url_display)}</a>",
                styles["link"],
            )
            res_rows.append([link_p, _safe_p(src.summary, styles["td"])])
        res_tbl = _styled_table(
            ["Source & Link", "What It Supports"],
            res_rows,
            [CONTENT_W * 0.52, CONTENT_W * 0.48],
            styles,
        )
        res_tbl.setStyle(TableStyle([
            ("TOPPADDING", (0, 1), (-1, -1), 4.6),
            ("BOTTOMPADDING", (0, 1), (-1, -1), 4.6),
        ]))
        story.append(res_tbl)

    doc.build(
        story,
        canvasmaker=lambda *args, **kwargs: NumberedCanvas(
            *args,
            startup_name=report.startup_name,
            generated_at=report.generated_at,
            **kwargs,
        ),
    )
    pdf_bytes = buf.getvalue()
    buf.close()
    return pdf_bytes


def save_report_pdf(report_id: int, startup_name: str, pdf_bytes: bytes) -> str:
    GENERATED_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", _pdf_text(startup_name)).strip("_").lower()[:40] or "startup"
    filename = f"worthit_validation_report_{report_id}_{slug}.pdf"
    target = GENERATED_REPORTS_DIR / filename
    target.write_bytes(pdf_bytes)
    return filename
