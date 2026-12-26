"""Page Network Planner : entreprise, bâtiments, départements -> plan global.

La page collecte le cahier des charges (entreprise, réseau principal,
méthode VLSM/FLSM, bâtiments, départements avec VLAN et DHCP) puis
délègue la génération à ``core.network_planner``. Le plan produit est
propagé aux autres vues (Dashboard, Topologie, Rapports).
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.network_planner import generate_plan
from core.validation import ValidationError, parse_network
from models.department import Department
from models.plan import AddressPlan, GatewayStrategy
from models.project import Building, NetworkProject
from ui import icons
from ui.components.cards import (
    Card,
    error_label,
    format_number,
    format_percent,
    icon_label,
    service_color,
)
from ui.components.delegates import EditableCellDelegate
from ui.settings_view import load_defaults
from ui.vlsm_view import EDITABLE_TEXT, KNOWN_NETWORKS

DEFAULT_BUILDINGS: tuple[str, ...] = ("Bâtiment A", "Bâtiment B")
# (bâtiment, département, équipements, VLAN, DHCP)
DEFAULT_DEPARTMENTS: tuple[tuple[str, str, int, int | None, bool], ...] = (
    ("Bâtiment A", "Commercial", 100, 10, True),
    ("Bâtiment A", "Administration", 50, 20, False),
    ("Bâtiment B", "Informatique", 25, 30, False),
    ("Bâtiment B", "Serveurs", 10, 40, True),
)


class NetworkPlannerView(QWidget):
    """Planification complète : bâtiments et départements d'une entreprise."""

    plan_generated = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.plan: AddressPlan | None = None
        self.project: NetworkProject | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        layout.addLayout(self._header())
        layout.addWidget(self._project_card())

        middle = QHBoxLayout()
        middle.setSpacing(14)
        middle.addWidget(self._buildings_card())
        middle.addWidget(self._departments_card(), stretch=1)
        layout.addLayout(middle)

        self.error = error_label()
        layout.addWidget(self.error)
        layout.addWidget(self._results_card(), stretch=1)

        for name in DEFAULT_BUILDINGS:
            self.buildings_list.addItem(name)
        for building, dept, hosts, vlan, dhcp in DEFAULT_DEPARTMENTS:
            self._append_department_row(building, dept, hosts, vlan, dhcp)
        self.generate()

    # -- construction ------------------------------------------------------
    def _header(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(16)
        layout.addWidget(icon_label("building", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Network Planner")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Concevez le plan d'adressage complet de votre entreprise : "
            "bâtiments, départements, VLAN et passerelles"
        )
        subtitle.setObjectName("PageSubtitle")
        subtitle.setWordWrap(True)
        texts.addWidget(title)
        texts.addWidget(subtitle)
        layout.addLayout(texts, stretch=1)
        return layout

    def _project_card(self) -> Card:
        card = Card("Projet réseau", "building")
        form = QVBoxLayout()
        form.setSpacing(12)

        strategy, count_gateway = load_defaults()

        row1 = QHBoxLayout()
        row1.setSpacing(14)
        row1.addWidget(QLabel("Entreprise :"))
        self.company_edit = QLineEdit("Réseau Entreprise")
        row1.addWidget(self.company_edit, stretch=1)
        row1.addWidget(QLabel("Réseau principal :"))
        self.network_combo = QComboBox()
        self.network_combo.setEditable(True)
        self.network_combo.addItems(KNOWN_NETWORKS)
        self.network_combo.setMinimumWidth(240)
        row1.addWidget(self.network_combo, stretch=1)
        form.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(14)
        row2.addWidget(QLabel("Méthode :"))
        self.method_combo = QComboBox()
        self.method_combo.addItems(["VLSM", "FLSM"])
        self.method_combo.setMinimumWidth(140)
        row2.addWidget(self.method_combo)
        row2.addWidget(QLabel("Passerelle :"))
        self.strategy_combo = QComboBox()
        for item in GatewayStrategy:
            self.strategy_combo.addItem(item.value, item)
        self.strategy_combo.setCurrentIndex(list(GatewayStrategy).index(strategy))
        self.strategy_combo.setMinimumWidth(240)
        row2.addWidget(self.strategy_combo, stretch=1)
        self.count_checkbox = QCheckBox("Compter la passerelle en supplément")
        self.count_checkbox.setChecked(count_gateway)
        row2.addWidget(self.count_checkbox)
        form.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addStretch(1)
        self.generate_button = QPushButton("Générer le plan d'adressage")
        self.generate_button.setObjectName("PrimaryButton")
        self.generate_button.setIcon(icons.qicon("play", "#FFFFFF", 18))
        self.generate_button.setIconSize(icons.pixmap("play", 18).size())
        self.generate_button.setMinimumWidth(320)
        self.generate_button.clicked.connect(self.generate)
        row3.addWidget(self.generate_button)
        form.addLayout(row3)

        card.root.addLayout(form)
        return card

    def _buildings_card(self) -> Card:
        card = Card("Bâtiments", "building")
        card.setFixedWidth(300)
        self.buildings_list = QListWidget()
        self.buildings_list.setMinimumHeight(150)
        self.buildings_list.currentItemChanged.connect(
            lambda _cur, _prev: self._refresh_building_combos()
        )
        card.root.addWidget(self.buildings_list, stretch=1)

        buttons = QHBoxLayout()
        self.add_building_button = QPushButton("Ajouter")
        self.add_building_button.setObjectName("GhostButton")
        self.add_building_button.setIcon(icons.qicon("plus", "#7FA8D0", 16))
        self.add_building_button.clicked.connect(self._prompt_building)
        buttons.addWidget(self.add_building_button)
        self.remove_building_button = QPushButton()
        self.remove_building_button.setObjectName("GhostButton")
        self.remove_building_button.setIcon(icons.qicon("trash", "#7FA8D0", 16))
        self.remove_building_button.setToolTip("Retirer le bâtiment sélectionné")
        self.remove_building_button.clicked.connect(self.remove_building)
        buttons.addWidget(self.remove_building_button)
        buttons.addStretch(1)
        card.root.addLayout(buttons)
        return card

    def _departments_card(self) -> Card:
        card = Card("Départements", "users")
        self.add_department_button = QPushButton("Ajouter un département")
        self.add_department_button.setObjectName("GhostButton")
        self.add_department_button.setIcon(icons.qicon("plus", "#7FA8D0", 16))
        self.add_department_button.clicked.connect(self.add_department)
        card.header.addWidget(self.add_department_button)
        self.remove_department_button = QPushButton()
        self.remove_department_button.setObjectName("GhostButton")
        self.remove_department_button.setIcon(icons.qicon("trash", "#7FA8D0", 16))
        self.remove_department_button.setToolTip(
            "Retirer la ligne sélectionnée"
        )
        self.remove_department_button.clicked.connect(self.remove_department)
        card.header.addWidget(self.remove_department_button)

        self.departments_table = QTableWidget(0, 5)
        self.departments_table.setObjectName("DepartmentsTable")
        self.departments_table.setHorizontalHeaderLabels(
            ["Bâtiment", "Département", "Équipements", "VLAN", "DHCP"]
        )
        self.departments_table.verticalHeader().setVisible(False)
        self.departments_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectItems
        )
        self.departments_table.setItemDelegate(
            EditableCellDelegate(self.departments_table)
        )
        header = self.departments_table.horizontalHeader()
        for column, width in enumerate((180, 200, 135, 95, 85)):
            header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.Interactive
            )
            self.departments_table.setColumnWidth(column, width)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        card.root.addWidget(self.departments_table)
        hint = QLabel(
            "VLAN : laissez vide si le département n'en a pas. "
            "Cochez DHCP si le service doit être fourni automatiquement."
        )
        hint.setObjectName("HintLabel")
        hint.setWordWrap(True)
        card.root.addWidget(hint)
        return card

    def _results_card(self) -> Card:
        card = Card("Plan d'adressage généré", "table")
        self.results_table = QTableWidget(0, 6)
        self.results_table.setHorizontalHeaderLabels(
            [
                "Service",
                "Équipements",
                "Passerelle",
                "Sous-réseau attribué",
                "Masque",
                "Plage utilisable",
            ]
        )
        self.results_table.verticalHeader().setVisible(False)
        self.results_table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.results_table.setSelectionMode(
            QTableWidget.SelectionMode.NoSelection
        )
        header = self.results_table.horizontalHeader()
        header.setMinimumSectionSize(110)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((260, 120, 165, 200, 185)):
            self.results_table.setColumnWidth(column, width)
        card.root.addWidget(self.results_table)
        self.results_stats = QLabel()
        self.results_stats.setObjectName("Muted")
        card.root.addWidget(self.results_stats)
        return card

    # -- bâtiments -----------------------------------------------------------
    def _building_names(self) -> list[str]:
        return [
            self.buildings_list.item(i).text()
            for i in range(self.buildings_list.count())
        ]

    def add_building(self, name: str) -> bool:
        """Ajoute un bâtiment ; retourne False si le nom est inutilisable."""
        cleaned = name.strip()
        if not cleaned:
            return False
        if cleaned.casefold() in {n.casefold() for n in self._building_names()}:
            return False
        self.buildings_list.addItem(cleaned)
        self._refresh_building_combos()
        return True

    def _prompt_building(self) -> None:
        name, ok = QInputDialog.getText(
            self, "Nouveau bâtiment", "Nom du bâtiment :"
        )
        if ok and not self.add_building(name):
            QMessageBox.warning(
                self,
                "Bâtiment",
                "Le nom est vide ou ce bâtiment existe déjà.",
            )

    def remove_building(self) -> None:
        row = self.buildings_list.currentRow()
        if row < 0:
            return
        self.buildings_list.takeItem(row)
        self._refresh_building_combos()

    def _refresh_building_combos(self) -> None:
        names = self._building_names()
        for row in range(self.departments_table.rowCount()):
            combo = self.departments_table.cellWidget(row, 0)
            if not isinstance(combo, QComboBox):
                continue
            current = combo.currentText()
            combo.blockSignals(True)
            combo.clear()
            combo.addItems(names)
            restored = current if current in names else (names[0] if names else "")
            combo.setCurrentText(restored)
            combo.blockSignals(False)

    # -- départements ---------------------------------------------------------
    def _append_department_row(
        self,
        building: str = "",
        name: str = "",
        hosts: int | str = "",
        vlan: int | str = "",
        dhcp: bool = False,
    ) -> None:
        table = self.departments_table
        row = table.rowCount()
        table.insertRow(row)
        table.setRowHeight(row, 35)

        combo = QComboBox()
        combo.setStyleSheet("QComboBox { padding: 4px 8px; }")
        combo.addItems(self._building_names())
        if building in self._building_names():
            combo.setCurrentText(building)
        table.setCellWidget(row, 0, combo)

        name_item = QTableWidgetItem(name)
        name_item.setForeground(EDITABLE_TEXT)
        table.setItem(row, 1, name_item)

        hosts_item = QTableWidgetItem(str(hosts))
        hosts_item.setForeground(EDITABLE_TEXT)
        hosts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, 2, hosts_item)

        vlan_item = QTableWidgetItem("" if vlan == "" else str(vlan))
        vlan_item.setForeground(EDITABLE_TEXT)
        vlan_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, 3, vlan_item)

        dhcp_item = QTableWidgetItem("")
        dhcp_item.setFlags(
            Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
            | Qt.ItemFlag.ItemIsUserCheckable
        )
        dhcp_item.setCheckState(
            Qt.CheckState.Checked if dhcp else Qt.CheckState.Unchecked
        )
        dhcp_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, 4, dhcp_item)

    def add_department(self) -> None:
        self._append_department_row()
        last = self.departments_table.rowCount() - 1
        self.departments_table.setCurrentCell(last, 1)
        self.departments_table.editItem(self.departments_table.item(last, 1))

    def remove_department(self) -> None:
        table = self.departments_table
        if table.rowCount() <= 1:
            return
        row = table.currentRow()
        table.removeRow(row if row >= 0 else table.rowCount() - 1)

    # -- génération -------------------------------------------------------------
    def _read_project(self) -> NetworkProject:
        network = parse_network(self.network_combo.currentText())
        buildings = tuple(Building(name) for name in self._building_names())

        departments: list[Department] = []
        table = self.departments_table
        for row in range(table.rowCount()):
            combo = table.cellWidget(row, 0)
            building = (
                combo.currentText().strip()
                if isinstance(combo, QComboBox)
                else ""
            )
            name_item = table.item(row, 1)
            hosts_item = table.item(row, 2)
            vlan_item = table.item(row, 3)
            dhcp_item = table.item(row, 4)
            name = name_item.text().strip() if name_item else ""
            hosts_text = hosts_item.text().strip() if hosts_item else ""
            vlan_text = vlan_item.text().strip() if vlan_item else ""
            if not name and not hosts_text:
                continue
            if not name:
                raise ValidationError("Chaque département doit avoir un nom.")
            try:
                hosts = int(hosts_text)
            except ValueError:
                raise ValidationError(
                    f"Nombre d'équipements invalide pour « {name} » : "
                    f"« {hosts_text} »."
                ) from None
            vlan_id: int | None = None
            if vlan_text:
                try:
                    vlan_id = int(vlan_text)
                except ValueError:
                    raise ValidationError(
                        f"VLAN invalide pour « {name} » : « {vlan_text} »."
                    ) from None
            dhcp = (
                dhcp_item is not None
                and dhcp_item.checkState() == Qt.CheckState.Checked
            )
            try:
                departments.append(
                    Department(
                        name,
                        hosts,
                        vlan_id=vlan_id,
                        dhcp=dhcp,
                        building=building or None,
                    )
                )
            except ValueError as error:
                raise ValidationError(str(error)) from error

        return NetworkProject(
            name=self.company_edit.text().strip(),
            network=network,
            buildings=buildings,
            departments=tuple(departments),
            method=self.method_combo.currentText(),
            strategy=GatewayStrategy(self.strategy_combo.currentData()),
            count_gateway=self.count_checkbox.isChecked(),
        )

    def generate(self) -> None:
        """Construit le projet depuis la saisie et génère le plan global."""
        try:
            project = self._read_project()
            plan = generate_plan(project)
        except (ValidationError, ValueError) as error:
            self._show_error(str(error))
            return
        self.error.hide()
        self.project = project
        self.plan = plan
        self._fill_results(plan)
        self.plan_generated.emit(plan)

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()
        self.plan = None
        self.results_table.setRowCount(0)
        self.results_stats.setText("")

    def _fill_results(self, plan: AddressPlan) -> None:
        table = self.results_table
        table.setRowCount(len(plan.subnets))
        for index, planned in enumerate(plan.subnets):
            table.setRowHeight(index, 35)
            gateway = (
                str(planned.subnet.gateway) if planned.subnet.gateway else "—"
            )
            values = [
                planned.subnet.name,
                str(planned.requested_hosts),
                gateway,
                str(planned.subnet.network),
                str(planned.details.netmask),
                f"{planned.details.first_usable} – {planned.details.last_usable}",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setIcon(icons.dot_pixmap(service_color(index)))
                elif column in (1, 2, 3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(index, column, item)
        table.resizeColumnsToContents()
        total_hosts = sum(p.requested_hosts or 0 for p in plan.subnets)
        self.results_stats.setText(
            f"{len(plan.subnets)} sous-réseaux · "
            f"{format_number(total_hosts)} équipements · "
            f"{format_number(plan.allocated_addresses)}/"
            f"{format_number(plan.parent.num_addresses)} adresses allouées "
            f"({format_percent(plan.utilization)})"
        )
