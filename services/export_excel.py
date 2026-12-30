"""Export Excel d'un plan d'adressage (Phase 5)."""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from models.plan import AddressPlan
from services.report import PLAN_HEADERS, plan_rows, summary_lines

_HEADER_FILL = PatternFill("solid", fgColor="1B4F8A")
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_LABEL_FONT = Font(bold=True)
_CENTER = Alignment(horizontal="center", vertical="center")

_COLUMN_WIDTHS = (34, 14, 18, 22, 20, 36, 20)


def export_plan_excel(plan: AddressPlan, path: str | Path) -> None:
    """Écrit le plan dans un classeur : feuille « Plan », feuille « Statistiques »."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Plan d'adressage"
    sheet.append(PLAN_HEADERS)
    for cell in sheet[1]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = _CENTER
    for row in plan_rows(plan):
        sheet.append([row[header] for header in PLAN_HEADERS])
    for index, width in enumerate(_COLUMN_WIDTHS, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"

    stats = workbook.create_sheet("Statistiques")
    for label, value in summary_lines(plan):
        stats.append([label, value])
    for row in stats.iter_rows(min_col=1, max_col=1):
        row[0].font = _LABEL_FONT
    stats.column_dimensions["A"].width = 24
    stats.column_dimensions["B"].width = 60

    workbook.save(path)
