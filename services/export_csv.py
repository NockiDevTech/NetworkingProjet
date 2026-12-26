"""Export CSV d'un plan d'adressage (Phase 5)."""

import csv
from pathlib import Path

from models.plan import AddressPlan
from services.report import PLAN_HEADERS, plan_rows


def export_plan_csv(plan: AddressPlan, path: str | Path) -> None:
    """Écrit le plan en CSV (« ; », UTF-8 avec BOM pour Excel)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(
            handle, fieldnames=PLAN_HEADERS, delimiter=";"
        )
        writer.writeheader()
        writer.writerows(plan_rows(plan))
