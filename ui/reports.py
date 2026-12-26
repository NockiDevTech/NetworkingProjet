"""Page Rapports : résumé du plan courant et boutons d'export (Phase 5)."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.plan import AddressPlan
from services.export_csv import export_plan_csv
from services.export_excel import export_plan_excel
from services.export_pdf import export_plan_pdf
from ui import icons
from ui.print_report import print_plan_report
from ui.components.cards import (
    Card,
    format_number,
    format_percent,
    icon_label,
    service_color,
)

class ReportsView(QWidget):
    """Résumé du plan courant, exports du rapport et historique."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("file-text", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Rapports")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Résumé du plan en cours et génération de rapports")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        layout.addLayout(header)

        summary_card = Card("Résumé du plan", "file-text")
        self.summary_label = QLabel()
        self.summary_label.setWordWrap(True)
        summary_card.root.addWidget(self.summary_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(12)
        for label_text, icon_name, handler in (
            ("Exporter en PDF", "file-text", self._export_pdf),
            ("Exporter en Excel", "table", self._export_excel),
            ("Exporter en CSV", "table", self._export_csv),
        ):
            button = QPushButton(label_text)
            button.setObjectName("OutlineButton")
            button.setIcon(icons.qicon(icon_name, "#7DB8F7", 18))
            button.clicked.connect(handler)
            buttons.addWidget(button)
        self.print_button = QPushButton("Imprimer le rapport")
        self.print_button.setObjectName("PrimaryButton")
        self.print_button.setIcon(icons.qicon("printer", "#FFFFFF", 18))
        self.print_button.clicked.connect(
            lambda: print_plan_report(self, self._plan)
        )
        buttons.addWidget(self.print_button)
        buttons.addStretch(1)
        summary_card.root.addLayout(buttons)
        layout.addWidget(summary_card)

        table_card = Card("Détail des sous-réseaux", "table")
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            [
                "Service",
                "Sous-réseau attribué",
                "Masque",
                "Passerelle",
                "Plage utilisable",
                "Adresses utilisables",
            ]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header_view = self.table.horizontalHeader()
        header_view.setMinimumSectionSize(110)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((180, 205, 185, 170, 280, 195)):
            self.table.setColumnWidth(column, width)
        table_card.root.addWidget(self.table)
        layout.addWidget(table_card, stretch=1)

        history_card = Card("Historique des projets", "folder")
        self.history_list = QListWidget()
        self.history_list.setFixedHeight(176)
        history_card.root.addWidget(self.history_list)
        layout.addWidget(history_card)

        self._plan: AddressPlan | None = None
        self._repo = None
        self.set_plan(None)

    def set_plan(self, plan: AddressPlan | None) -> None:
        """Affiche le résumé et le détail du plan courant."""
        self._plan = plan
        self.table.setRowCount(0)
        if plan is None or not plan.subnets:
            self.summary_label.setText(
                "Aucun plan généré pour le moment. Ouvrez le VLSM Planner "
                "ou la page Subnetting pour en créer un."
            )
            return
        total_hosts = sum(p.requested_hosts or 0 for p in plan.subnets)
        self.summary_label.setText(
            f"Réseau principal : {plan.parent} · Méthode : {plan.method} · "
            f"{len(plan.subnets)} sous-réseaux · "
            f"{format_number(total_hosts)} équipements demandés · "
            f"{format_number(plan.allocated_addresses)}/"
            f"{format_number(plan.parent.num_addresses)} adresses allouées "
            f"({format_percent(plan.utilization)} du bloc)."
        )
        for index, planned in enumerate(plan.subnets):
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row, 36)
            gateway = str(planned.subnet.gateway) if planned.subnet.gateway else "—"
            values = [
                planned.subnet.name,
                str(planned.subnet.network),
                str(planned.details.netmask),
                gateway,
                f"{planned.details.first_usable} – {planned.details.last_usable}",
                format_number(planned.details.usable_hosts),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setIcon(icons.dot_pixmap(service_color(index)))
                elif column == 4:
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                    )
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()

    def set_repository(self, repository) -> None:
        """Branche le dépôt SQLite (historique des projets)."""
        self._repo = repository
        self.refresh_history()

    def refresh_history(self) -> None:
        """Recharge la liste des dernières actions enregistrées."""
        self.history_list.clear()
        if self._repo is None:
            return
        for entry in self._repo.history(limit=50):
            when = entry.created_at.replace("T", " ")[:16]
            self.history_list.addItem(f"{when} — {entry.action} : {entry.detail}")

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().showEvent(event)
        self.refresh_history()

    def _ensure_plan(self) -> AddressPlan | None:
        if self._plan is None or not self._plan.subnets:
            QMessageBox.warning(
                self, "Export",
                "Aucun plan à exporter : générez d'abord un plan.",
            )
            return None
        return self._plan

    def _save_dialog(self, default_name: str, filters: str) -> str:
        path, _ = QFileDialog.getSaveFileName(self, "Exporter", default_name, filters)
        return path

    def _export_pdf(self) -> None:
        plan = self._ensure_plan()
        if plan is not None:
            path = self._save_dialog("rapport-plan.pdf", "PDF (*.pdf)")
            if path:
                export_plan_pdf(plan, path)

    def _export_excel(self) -> None:
        plan = self._ensure_plan()
        if plan is not None:
            path = self._save_dialog("plan.xlsx", "Excel (*.xlsx)")
            if path:
                export_plan_excel(plan, path)

    def _export_csv(self) -> None:
        plan = self._ensure_plan()
        if plan is not None:
            path = self._save_dialog("plan.csv", "CSV (*.csv)")
            if path:
                export_plan_csv(plan, path)
