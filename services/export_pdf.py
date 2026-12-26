"""Export PDF professionnel d'un plan d'adressage (Phase 5)."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from models.plan import AddressPlan
from services.report import PLAN_HEADERS, plan_rows, plan_title, summary_lines

_HEADER_BG = colors.HexColor("#1B4F8A")
_GRID = colors.HexColor("#B9C6DA")
_FOOTER_COLOR = colors.HexColor("#5A6B82")


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(_FOOTER_COLOR)
    canvas.drawString(15 * mm, 10 * mm, "IP Architect — Plan d'adressage")
    canvas.drawRightString(A4[0] - 15 * mm, 10 * mm, f"Page {doc.page}")
    canvas.restoreState()


def export_plan_pdf(
    plan: AddressPlan, path: str | Path, title: str | None = None
) -> None:
    """Écrit un rapport PDF : résumé du plan puis tableau des sous-réseaux."""
    styles = getSampleStyleSheet()
    heading = title or plan_title(plan)
    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=15 * mm,
        rightMargin=15 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=heading,
    )

    story = [Paragraph(heading, styles["Title"]), Spacer(1, 3 * mm)]

    summary = Table(
        [[label, value] for label, value in summary_lines(plan)],
        colWidths=[48 * mm, 117 * mm],
    )
    summary.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.HexColor("#D5DCE8")),
            ]
        )
    )
    story += [summary, Spacer(1, 6 * mm)]

    available = A4[0] - 30 * mm
    fractions = (0.22, 0.10, 0.12, 0.15, 0.13, 0.21, 0.07)
    col_widths = [available * fraction for fraction in fractions]
    data = [PLAN_HEADERS] + [
        [str(row[header]) for header in PLAN_HEADERS] for row in plan_rows(plan)
    ]
    table = Table(data, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), _HEADER_BG),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, _GRID),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#EEF3FA")],
                ),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(table)
    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
