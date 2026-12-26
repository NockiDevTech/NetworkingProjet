"""Page Topologie : schéma du plan courant et tableau des sous-réseaux."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from models.plan import AddressPlan
from ui import icons
from ui.components.cards import Card, icon_label, service_color
from ui.components.topology_widget import TopologyItem, TopologyWidget


class TopologyView(QWidget):
    """Représentation graphique du plan généré (VLSM ou FLSM)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("topology", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Topologie réseau")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Le routeur principal et les sous-réseaux du plan en cours")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        self.export_png_button = QPushButton("Exporter en PNG")
        self.export_png_button.setObjectName("GhostButton")
        self.export_png_button.setIcon(icons.qicon("upload", "#7FA8D0", 16))
        self.export_png_button.clicked.connect(self.export_topology_png)
        header.addWidget(self.export_png_button)
        layout.addLayout(header)

        schema_card = Card("Topologie suggérée", "users")
        self.topology_widget = TopologyWidget()
        schema_card.root.addWidget(self.topology_widget)
        layout.addWidget(schema_card)

        table_card = Card("Sous-réseaux du plan", "table")
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["Service", "Sous-réseau attribué", "Passerelle", "Masque", "Plage utilisable"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header_view = self.table.horizontalHeader()
        header_view.setMinimumSectionSize(110)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((190, 205, 175, 185, 300)):
            self.table.setColumnWidth(column, width)
        table_card.root.addWidget(self.table)
        layout.addWidget(table_card, stretch=1)

        self.set_plan(None)

    def set_theme(self, theme: str) -> None:
        """Propage le thème au schéma dessiné (textes lisibles)."""
        self.topology_widget.set_theme(theme)

    def set_plan(self, plan: AddressPlan | None) -> None:
        """Affiche le plan courant (ou l'état vide si aucun plan)."""
        self.table.setRowCount(0)
        self.topology_widget.set_subnets([])
        if plan is None or not plan.subnets:
            return
        items: list[TopologyItem] = []
        for index, planned in enumerate(plan.subnets):
            hosts = planned.requested_hosts
            label = f"({hosts} hôte)" if hosts == 1 else f"({hosts} hôtes)"
            if hosts is None:
                label = ""
            items.append(
                TopologyItem(
                    planned.subnet.name,
                    str(planned.subnet.network),
                    label,
                    service_color(index),
                )
            )
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setRowHeight(row, 36)
            gateway = str(planned.subnet.gateway) if planned.subnet.gateway else "—"
            values = [
                planned.subnet.name,
                str(planned.subnet.network),
                gateway,
                str(planned.details.netmask),
                f"{planned.details.first_usable} – {planned.details.last_usable}",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setIcon(icons.dot_pixmap(service_color(index)))
                elif column == 4:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                else:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, column, item)
        self.table.resizeColumnsToContents()
        self.topology_widget.set_subnets(items)

    def export_topology_png(self) -> None:
        """Enregistre le schéma de topologie en image PNG."""
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exporter la topologie",
            "topologie.png",
            "Image PNG (*.png)",
        )
        if not path:
            return
        if self.topology_widget.grab().save(path):
            QMessageBox.information(
                self, "Topologie", f"Image enregistrée :\n{path}"
            )
        else:
            QMessageBox.warning(
                self, "Topologie", "L'enregistrement de l'image a échoué."
            )
