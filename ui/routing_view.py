"""Page Planificateur de routage, adossée au Concepteur de topologie.

Les routes connectées sont déduites automatiquement des interfaces IP
des routeurs du schéma ; l'utilisateur ajoute routes statiques et route
par défaut. La page vérifie chaque route (saut suivant joignable,
chevauchements, doublons), indique la joignabilité de tous les réseaux
depuis le routeur choisi (routage inter-VLAN inclus) et exporte la
configuration Cisco IOS correspondante.

Toute la logique vit dans ``core.routing`` et ``models.routing`` ; cette
vue présente et fait circuler les modifications.
"""

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.routing import build_entries, reachability, routers_of
from models.routing import RoutingData
from models.topology import Topology
from services.config_routing import all_configs
from ui import icons
from ui.components.cards import Card, error_label, icon_label

_LEVEL_COLORS = {
    "dark": {"ok": "#2CD566", "warn": "#F5A623", "error": "#F87171", "text": "#DCE7F5"},
    "light": {"ok": "#1FA84F", "warn": "#C77400", "error": "#D93B3B", "text": "#17293F"},
}


class RoutingView(QWidget):
    """Planificateur de routage : tables, saisie, vérification, export."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._repo = None
        self._project_id: int | None = None
        self._theme = "dark"
        self._data = RoutingData()
        self._topology_fn = None
        self._entries = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("route", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Planificateur de routage")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Routes connectées déduites des interfaces du schéma, routes "
            "statiques et route par défaut, joignabilité inter-VLAN"
        )
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        self._export_button = QPushButton("Exporter la configuration Cisco")
        self._export_button.setObjectName("GhostButton")
        self._export_button.setIcon(icons.qicon("upload", "#7FA8D0", 16))
        self._export_button.clicked.connect(self.export_cisco)
        header.addWidget(self._export_button)
        layout.addLayout(header)

        layout.addWidget(self._table_card(), stretch=2)

        bottom = QHBoxLayout()
        bottom.setSpacing(14)
        bottom.addWidget(self._add_card())
        bottom.addWidget(self._reach_card(), stretch=1)
        layout.addLayout(bottom, stretch=1)

    # -- construction ---------------------------------------------------------

    def _table_card(self) -> Card:
        card = Card("Table de routage", "route")
        root = card.root

        top = QHBoxLayout()
        top.addWidget(QLabel("Routeur :"))
        self.router_combo = QComboBox()
        self.router_combo.currentIndexChanged.connect(
            lambda *_a: self._rebuild_tables()
        )
        top.addWidget(self.router_combo, stretch=1)
        self._delete_button = QPushButton("Supprimer la route sélectionnée")
        self._delete_button.setObjectName("GhostButton")
        self._delete_button.setIcon(icons.qicon("trash", "#F87171", 16))
        self._delete_button.clicked.connect(self.delete_selected)
        top.addWidget(self._delete_button)
        root.addLayout(top)

        self._empty_label = QLabel(
            "Aucun routeur dans la topologie : dessinez-en un dans le "
            "Concepteur, reliez-le et donnez une adresse IP à ses interfaces."
        )
        self._empty_label.setObjectName("Muted")
        self._empty_label.setWordWrap(True)
        root.addWidget(self._empty_label)

        self._routes_table = QTableWidget(0, 6)
        self._routes_table.setHorizontalHeaderLabels(
            ["Type", "Destination", "Masque", "Saut suivant", "Interface", "Vérification"]
        )
        self._routes_table.verticalHeader().setVisible(False)
        self._routes_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self._routes_table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )
        self._routes_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        header = self._routes_table.horizontalHeader()
        header.setStretchLastSection(True)
        for column in range(5):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        root.addWidget(self._routes_table)
        return card

    def _add_card(self) -> Card:
        card = Card("Ajouter une route", "plus")
        root = card.root

        root.addWidget(QLabel("Destination (réseau/préfixe) :"))
        self.destination_edit = QLineEdit()
        self.destination_edit.setPlaceholderText("192.168.20.0/24")
        root.addWidget(self.destination_edit)
        root.addWidget(QLabel("Saut suivant :"))
        self.next_hop_edit = QLineEdit()
        self.next_hop_edit.setPlaceholderText("192.168.10.2")
        root.addWidget(self.next_hop_edit)

        buttons = QHBoxLayout()
        self._add_static_button = QPushButton("Route statique")
        self._add_static_button.setObjectName("OutlineButton")
        self._add_static_button.clicked.connect(self.add_static_route)
        buttons.addWidget(self._add_static_button)
        self._add_default_button = QPushButton("Route par défaut")
        self._add_default_button.setObjectName("OutlineButton")
        self._add_default_button.clicked.connect(self.add_default_route)
        buttons.addWidget(self._add_default_button)
        root.addLayout(buttons)

        self._form_error = error_label()
        root.addWidget(self._form_error)
        root.addStretch(1)
        return card

    def _reach_card(self) -> Card:
        card = Card("Joignabilité des réseaux", "share")
        root = card.root
        self._reach_table = QTableWidget(0, 2)
        self._reach_table.setHorizontalHeaderLabels(["Réseau", "Statut"])
        self._reach_table.verticalHeader().setVisible(False)
        self._reach_table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )
        self._reach_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        header = self._reach_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        root.addWidget(self._reach_table)
        return card

    # -- API publique (fenêtre principale, tests) -------------------------------

    def set_repository(self, repository) -> None:
        self._repo = repository
        self.load_for_project(None)

    def bind_topology_source(self, fn) -> None:
        """Source de la topologie courante (fonction sans argument)."""
        self._topology_fn = fn

    def load_for_project(self, project_id: int | None) -> None:
        self._project_id = project_id
        raw = self._repo.load_routing(project_id) if self._repo else None
        self._data = RoutingData.from_dict(raw)
        self.refresh()

    def adopt_project(self, project_id: int) -> None:
        """Rattache les routes autonomes au projet nouvellement créé."""
        if self._project_id is not None:
            return
        if self._repo is not None:
            self._repo.adopt_routing(project_id)
        self._project_id = project_id

    def set_theme(self, theme: str) -> None:
        """Couleurs des statuts adaptées au thème (contraste)."""
        self._theme = theme
        self._rebuild_tables()

    def routing_data(self) -> RoutingData:
        return self._data

    def topology(self) -> Topology:
        if self._topology_fn is None:
            return Topology()
        topo = self._topology_fn()
        return topo if topo is not None else Topology()

    def selected_router_id(self) -> int | None:
        return self.router_combo.currentData()

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().showEvent(event)
        self.refresh()

    # -- rafraîchissement -----------------------------------------------------------

    def refresh(self) -> None:
        """Recharge routeurs, tables et vérifications depuis le schéma."""
        try:
            topology = self.topology()
        except RuntimeError:  # fenêtre en cours de destruction
            return
        routers = routers_of(topology)
        self._data.prune({r.id for r in routers})
        selected = self.selected_router_id()
        self.router_combo.blockSignals(True)
        self.router_combo.clear()
        for router in routers:
            self.router_combo.addItem(router.name, router.id)
        index = next(
            (
                i
                for i in range(self.router_combo.count())
                if self.router_combo.itemData(i) == selected
            ),
            0,
        )
        if routers:
            self.router_combo.setCurrentIndex(index)
        self.router_combo.blockSignals(False)

        has_routers = bool(routers)
        self._empty_label.setVisible(not has_routers)
        self._routes_table.setVisible(has_routers)
        self._delete_button.setEnabled(has_routers)
        self._add_static_button.setEnabled(has_routers)
        self._add_default_button.setEnabled(has_routers)
        self.destination_edit.setEnabled(has_routers)
        self.next_hop_edit.setEnabled(has_routers)
        self._rebuild_tables()

    def _rebuild_tables(self) -> None:
        colors = _LEVEL_COLORS.get(self._theme, _LEVEL_COLORS["dark"])
        router_id = self.selected_router_id()
        self._routes_table.setRowCount(0)
        self._reach_table.setRowCount(0)
        self._entries = []
        if router_id is None:
            return
        topology = self.topology()
        router = topology.device(router_id)
        if router is None:
            return
        self._entries = build_entries(topology, self._data, router)
        for entry in self._entries:
            row = self._routes_table.rowCount()
            self._routes_table.insertRow(row)
            values = [
                entry.kind,
                str(entry.destination),
                str(entry.destination.netmask),
                entry.next_hop or "—",
                entry.out_interface or "—",
                entry.status,
            ]
            for column, value in enumerate(values):
                if column == 5:
                    # Le QSS global impose la couleur des items : un QLabel
                    # par cellule garantit le code couleur du statut.
                    label = QLabel(value)
                    label.setStyleSheet(
                        f"color: {colors.get(entry.level, colors['text'])};"
                    )
                    self._routes_table.setCellWidget(row, column, label)
                else:
                    self._routes_table.setItem(row, column, QTableWidgetItem(value))

        statuses = reachability(topology, self._data).get(router_id, {})
        for network, status in statuses.items():
            row = self._reach_table.rowCount()
            self._reach_table.insertRow(row)
            self._reach_table.setItem(row, 0, QTableWidgetItem(str(network)))
            color = colors["error"] if status == "Non joignable" else colors["ok"]
            label = QLabel(status)
            label.setStyleSheet(f"color: {color};")
            self._reach_table.setCellWidget(row, 1, label)

    # -- saisie ------------------------------------------------------------------------

    def _add_route(self, destination: str, next_hop: str) -> bool:
        router_id = self.selected_router_id()
        if router_id is None:
            self._show_error("Aucun routeur sélectionné.")
            return False
        try:
            self._data.add_route(router_id, destination, next_hop)
        except ValueError as error:
            self._show_error(str(error))
            return False
        self._form_error.hide()
        self.destination_edit.clear()
        self.next_hop_edit.clear()
        self._save()
        self._rebuild_tables()
        return True

    def add_static_route(self) -> bool:
        return self._add_route(
            self.destination_edit.text(), self.next_hop_edit.text()
        )

    def add_default_route(self) -> bool:
        return self._add_route("0.0.0.0/0", self.next_hop_edit.text())

    def delete_selected(self) -> None:
        row = self._routes_table.currentRow()
        if row < 0 or row >= len(self._entries):
            return
        entry = self._entries[row]
        if entry.route_index is None:
            self._show_error(
                "Les routes connectées sont automatiques : elles viennent "
                "des interfaces IP du routeur dans le Concepteur."
            )
            return
        if self._data.remove_route(entry.route_index):
            self._form_error.hide()
            self._save()
            self._rebuild_tables()

    def _show_error(self, message: str) -> None:
        self._form_error.setText(message)
        self._form_error.show()

    # -- export ---------------------------------------------------------------------------

    def export_cisco(self) -> None:
        topology = self.topology()
        if not routers_of(topology):
            QMessageBox.warning(
                self,
                "Export Cisco",
                "Aucun routeur dans la topologie : rien à exporter.",
            )
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Exporter la configuration Cisco",
            "routage_cisco.txt",
            "Configuration Cisco (*.txt)",
        )
        if not path:
            return
        Path(path).write_text(
            all_configs(topology, self._data), encoding="utf-8"
        )
        QMessageBox.information(
            self, "Export Cisco", f"Configuration enregistrée :\n{path}"
        )

    def _save(self) -> None:
        if self._repo is not None:
            self._repo.save_routing(self._project_id, self._data.to_dict())
