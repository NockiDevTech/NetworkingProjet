"""Impression directe d'un rapport de plan (Phase 5)."""

import html

from PySide6.QtGui import QTextDocument
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import QMessageBox, QWidget

from models.plan import AddressPlan
from services.report import PLAN_HEADERS, plan_rows, plan_title, summary_lines


def plan_html(plan: AddressPlan) -> str:
    """Document HTML du rapport (résumé + tableau des sous-réseaux)."""
    header = "".join(f"<th>{html.escape(name)}</th>" for name in PLAN_HEADERS)
    body = ""
    for row in plan_rows(plan):
        cells = "".join(
            f"<td>{html.escape(str(row[name]))}</td>" for name in PLAN_HEADERS
        )
        body += f"<tr>{cells}</tr>"
    summary = "".join(
        f"<p><b>{html.escape(label)} :</b> {html.escape(value)}</p>"
        for label, value in summary_lines(plan)
    )
    return (
        f"<h1>IP Architect — {html.escape(plan_title(plan))}</h1>"
        f"{summary}"
        f'<table border="1" cellspacing="0" cellpadding="4">'
        f"<thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>"
    )


def print_plan_report(parent: QWidget, plan: AddressPlan | None) -> None:
    """Affiche le dialogue d'impression puis imprime le rapport du plan."""
    if plan is None:
        QMessageBox.warning(
            parent,
            "Impression",
            "Aucun plan à imprimer : générez d'abord un plan.",
        )
        return
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    dialog = QPrintDialog(printer, parent)
    if not dialog.exec():
        return
    document = QTextDocument()
    document.setHtml(plan_html(plan))
    document.print_(printer)
