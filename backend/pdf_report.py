"""Offline PDF report generator using ReportLab + embedded Noto Sans Devanagari font."""
import io
import os
from datetime import datetime, timezone
from typing import Dict, List

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONT_PATH = os.path.join(os.path.dirname(__file__), "fonts", "NotoSansDevanagari.ttf")
LOGO_SVG_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend", "public", "logos", "rootfix-logo.svg")
)
_FONT_REGISTERED = False


def _make_pdf_logo(size: float = 36.0) -> Drawing:
    """Create a crisp vector RootFix logo matching frontend/public/logos/rootfix-logo.svg."""
    d = Drawing(size, size)
    s = size / 128.0
    d.add(Rect(4 * s, 4 * s, 120 * s, 120 * s, rx=24 * s, ry=24 * s, fillColor=colors.HexColor("#0B1F3A"), strokeWidth=0))
    teal = colors.HexColor("#14B8A6")
    # Stem (y inverted in ReportLab Drawing: 128 - svg_y)
    d.add(Line(64 * s, (128 - 26) * s, 64 * s, (128 - 62) * s, strokeColor=teal, strokeWidth=8 * s, strokeLineCap=1))
    # Tick mark
    d.add(PolyLine([44 * s, (128 - 38) * s, 58 * s, (128 - 52) * s, 88 * s, (128 - 24) * s], strokeColor=teal, strokeWidth=8 * s, strokeLineCap=1, strokeLineJoin=1))
    # Root branches
    d.add(PolyLine([64 * s, (128 - 62) * s, 48 * s, (128 - 79) * s, 34 * s, (128 - 98) * s], strokeColor=teal, strokeWidth=7 * s, strokeLineCap=1, strokeLineJoin=1))
    d.add(Line(64 * s, (128 - 62) * s, 64 * s, (128 - 104) * s, strokeColor=teal, strokeWidth=7 * s, strokeLineCap=1))
    d.add(PolyLine([64 * s, (128 - 62) * s, 80 * s, (128 - 79) * s, 94 * s, (128 - 98) * s], strokeColor=teal, strokeWidth=7 * s, strokeLineCap=1, strokeLineJoin=1))
    return d


def _ensure_font() -> str:
    global _FONT_REGISTERED
    if not _FONT_REGISTERED and os.path.exists(FONT_PATH):
        try:
            pdfmetrics.registerFont(TTFont("NotoDeva", FONT_PATH))
            _FONT_REGISTERED = True
        except Exception:
            pass
    return "NotoDeva" if _FONT_REGISTERED else "Helvetica"


def build_rootfix_pdf(
    lang: str,
    kpis: Dict,
    clusters_with_recs: List[Dict],
) -> bytes:
    """Build a bilingual (Hindi or English) RootFix summary PDF and return bytes."""
    font_name = _ensure_font()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=42,
        bottomMargin=44,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RFTitle",
        parent=styles["Title"],
        fontName=font_name,
        fontSize=17,
        leading=22,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=6,
    )
    h2_style = ParagraphStyle(
        "RFH2",
        parent=styles["Heading2"],
        fontName=font_name,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#1e3a8a"),
        spaceBefore=10,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "RFBody",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1e293b"),
    )
    small_style = ParagraphStyle(
        "RFSmall",
        parent=styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
    )

    is_hi = lang == "hi"
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    story = []

    if is_hi:
        t_para = Paragraph("रूटफिक्स (RootFix) — जन-शिकायत मूल कारण रिपोर्ट", title_style)
        sub_para = Paragraph(f"दिनांक: {date_str} | क्षेत्र: भोपाल जिला (सिंथेटिक डेटा)", small_style)
    else:
        t_para = Paragraph("RootFix — Public Grievance Root-Cause Report", title_style)
        sub_para = Paragraph(f"Generated: {date_str} | Region: Bhopal District (Synthetic Data)", small_style)

    if os.path.exists(LOGO_SVG_PATH):
        logo_drawing = _make_pdf_logo(38.0)
        header_tbl = Table([[logo_drawing, [t_para, sub_para]]], colWidths=[48, 470])
        header_tbl.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        story.append(header_tbl)
    else:
        story.append(t_para)
        story.append(sub_para)

    story.append(Spacer(1, 10))

    # Summary KPIs table
    if is_hi:
        kpi_data = [
            ["कुल शिकायतें", "दोहराव दर (Repeat Rate)", "सक्रिय हॉटस्पॉट", "दर्ज कार्रवाइयाँ"],
            [
                str(kpis.get("total_complaints", 0)),
                f"{kpis.get('repeat_rate', 0)}%",
                str(kpis.get("active_hotspots", 0)),
                str(kpis.get("actions_closed", 0)),
            ],
        ]
    else:
        kpi_data = [
            ["Total Complaints", "Repeat Rate", "Active Hotspots", "Interventions Logged"],
            [
                str(kpis.get("total_complaints", 0)),
                f"{kpis.get('repeat_rate', 0)}%",
                str(kpis.get("active_hotspots", 0)),
                str(kpis.get("actions_closed", 0)),
            ],
        ]

    kpi_table = Table(kpi_data, colWidths=[125, 130, 125, 130])
    kpi_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), font_name),
                ("FONTSIZE", (0, 0), (-1, 0), 9),
                ("FONTSIZE", (0, 1), (-1, 1), 12),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#f8fafc")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0f172a")),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    story.append(
        Paragraph(
            "प्रमुख मूल-कारण क्लस्टर एवं अधिकारी सुझाव" if is_hi else "Top Root-Cause Clusters & Recommended Actions",
            h2_style,
        )
    )

    for idx, item in enumerate(clusters_with_recs[:8], start=1):
        c_title = (item.get("title_hi") or item.get("title")) if is_hi else item.get("title")
        c_root = (item.get("root_cause_hi") or item.get("root_cause")) if is_hi else item.get("root_cause")
        act = (item.get("action_hi") or item.get("action_en")) if is_hi else item.get("action_en")
        why_hi = item.get("why_hi") or ""
        status = (item.get("rec_status") or "pending").upper()

        story.append(
            Paragraph(
                f"<b>{idx}. {c_title}</b> ({item.get('block')}, {item.get('district')} — {item.get('complaint_count')} complaints, {item.get('repeat_rate')}% repeat)",
                body_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>{'मूल कारण' if is_hi else 'Root Cause'}:</b> {c_root}",
                small_style,
            )
        )
        story.append(
            Paragraph(
                f"<b>{'सुझावित कार्रवाई' if is_hi else 'Recommended Action'}:</b> {act} | <b>{'स्थिति' if is_hi else 'Officer Status'}:</b> {status}",
                small_style,
            )
        )
        if why_hi:
            story.append(Paragraph(f"<b>हिंदी व्याख्या:</b> {why_hi}", small_style))
        story.append(Spacer(1, 8))

    def _draw_footer(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont(font_name, 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        footer_txt = (
            "सिंथेटिक डेटा। अंतिम निर्णय अधिकारी का ही होगा। — Synthetic data. Officer is the final decision maker."
            if is_hi
            else "Synthetic data. Officer is the final decision maker."
        )
        canvas.drawCentredString(A4[0] / 2.0, 22, footer_txt)
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
