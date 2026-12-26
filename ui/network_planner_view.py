"""Page Network Planner : entreprise, bâtiments, départements -> plan global.

La page collecte le cahier des charges (entreprise, réseau principal,
méthode VLSM/FLSM, bâtiments, départements avec VLAN et DHCP) puis
délègue la génération à ``core.network_planner``. Le plan produit est
propagé aux autres vues (Dashboard, Topologie, Rapports).
"""

from ipaddress import IPv4Network

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont, QFontMetrics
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

from core.advice import plan_advice
from core.network_planner import generate_plan
from core.subnetting import dhcp_pool, explain_planned_subnet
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
from ui.components.address_map import AddressMapWidget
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
                "Plage utilisable",
                "Plage DHCP",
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
        header.setMinimumSectionSize(90)
        # Tableau dense (6 colonnes) : police locale réduite pour que tout
        # tienne dans la carte sans défilement horizontal. Une feuille de
        # style locale est nécessaire : le QSS global (13 px) primerait
        # sur setFont(). Le masque est redondant avec la notation CIDR ;
        # il reste dans les exports.
        self.results_table.setStyleSheet(
            "QTableWidget { font-size: 11px; }"
            "QHeaderView::section { font-size: 11px; }"
        )
        for column, width in enumerate((235, 105, 125, 175, 250)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            self.results_table.setColumnWidth(column, width)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Interactive)
        self.address_map = AddressMapWidget()
        card.root.addWidget(self.address_map)
        card.root.addWidget(self.results_table)
        self.results_stats = QLabel()
        self.results_stats.setObjectName("Muted")
        card.root.addWidget(self.results_stats)
        self.advice_label = QLabel()
        self.advice_label.setObjectName("Muted")
        self.advice_label.setWordWrap(True)
        card.root.addWidget(self.advice_label)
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
        self.address_map.set_plan(None)
        self.advice_label.setText("")

    def _fill_results(self, plan: AddressPlan) -> None:
        table = self.results_table
        dhcp_names = {
            f"{d.building} — {d.name.strip()}"
            for d in (self.project.departments if self.project else ())
            if d.dhcp and d.building
        }
        table.setRowCount(len(plan.subnets))
        for index, planned in enumerate(plan.subnets):
            table.setRowHeight(index, 35)
            gateway = (
                str(planned.subnet.gateway) if planned.subnet.gateway else "—"
            )
            pool = (
                dhcp_pool(planned.details, planned.subnet.gateway)
                if planned.subnet.name in dhcp_names
                else None
            )
            dhcp_text = f"{pool[0]} – {pool[1]}" if pool else "—"
            values = [
                planned.subnet.name,
                str(planned.requested_hosts),
                gateway,
                str(planned.subnet.network),
                f"{planned.details.first_usable} – {planned.details.last_usable}",
                dhcp_text,
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setIcon(icons.dot_pixmap(service_color(index)))
                    item.setToolTip(explain_planned_subnet(planned))
                elif column in (1, 2, 3, 5):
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
        self.address_map.set_plan(plan)
        self.advice_label.setText(
            "\n".join(f"• {item}" for item in plan_advice(plan))
        )

    def _fit_results_columns(self) -> None:
        """Ajuste les colonnes au contenu, puis réduit si le total déborde.

        Appelé à l'affichage et aux redimensionnements (la largeur réelle
        n'est connue qu'une fois la page visible). Les largeurs plancher,
        calculées depuis les métriques de la police rendue, garantissent
        la lisibilité des adresses ; la colonne Service — dont le nom est
        rappelé dans l'infobulle pédagogique — absorbe l'excédent.
        """
        table = self.results_table
        if table.rowCount() == 0 or not table.isVisible():
            return
        available = table.viewport().width()
        if available <= 0:
            return
        table.resizeColumnsToContents()
        widths = [table.columnWidth(i) for i in range(table.columnCount())]
        metrics = QFontMetrics(table.font())
        header_metrics = QFontMetrics(table.horizontalHeader().font())

        def _floor(text: str, extra: int = 0) -> int:
            return metrics.horizontalAdvance(text) + 16 + extra

        def _header_floor(text: str) -> int:
            return header_metrics.horizontalAdvance(text) + 20

        floors = [
            _floor("Service", 19),
            _header_floor("Équipements"),
            _floor("255.255.255.255") + 6,
            _header_floor("Sous-réseau attribué"),
            max(_floor("Plage utilisable"), int(0.85 * widths[4])),
            max(_floor("Plage DHCP"), int(0.85 * widths[5])),
        ]
        total = sum(widths)
        # Réduit d'abord les colonnes à en-tête (marge) ; le nom du service
        # et les plages d'adresses sont préservés en priorité.
        for column in (1, 2, 3, 4, 5, 0):
            if total <= available:
                break
            reduction = min(widths[column] - floors[column], total - available)
            if reduction > 0:
                widths[column] -= reduction
                total -= reduction
        for column, width in enumerate(widths):
            table.setColumnWidth(column, width)

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().showEvent(event)
        self._fit_results_columns()

    def resizeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().resizeEvent(event)
        self._fit_results_columns()

    def load_project(self, project: NetworkProject) -> None:
        """Charge un projet complet dans la page et génère son plan."""
        self.company_edit.setText(project.name)
        self.network_combo.setCurrentText(str(project.network))
        self.method_combo.setCurrentText(project.method)
        self.strategy_combo.setCurrentIndex(
            list(GatewayStrategy).index(project.strategy)
        )
        self.count_checkbox.setChecked(project.count_gateway)
        self.buildings_list.clear()
        for building in project.buildings:
            self.buildings_list.addItem(building.name)
        self.departments_table.setRowCount(0)
        for department in project.departments:
            self._append_department_row(
                department.building or "",
                department.name,
                department.host_count,
                department.vlan_id if department.vlan_id is not None else "",
                department.dhcp,
            )
        if not project.departments:
            self._append_department_row()
        self.generate()


def blank_project() -> NetworkProject:
    """Projet vierge proposé par « Nouveau projet »."""
    return NetworkProject(
        name="Nouveau projet",
        network=IPv4Network("192.168.1.0/24"),
        buildings=(Building("Bâtiment principal"),),
        departments=(
            Department("Service", 10, building="Bâtiment principal"),
        ),
    )


def template_projects() -> dict[str, NetworkProject]:
    """Modèles de projets prêts à adapter (menu « Nouveau projet »)."""
    return {
        "petite_entreprise": NetworkProject(
            name="Petite entreprise",
            network=IPv4Network("192.168.1.0/24"),
            buildings=(Building("Bureau"),),
            departments=(
                Department("Accueil", 20, vlan_id=10, dhcp=True, building="Bureau"),
                Department("Comptabilité", 15, vlan_id=20, building="Bureau"),
                Department("Atelier", 30, vlan_id=30, dhcp=True, building="Bureau"),
            ),
        ),
        "ecole": NetworkProject(
            name="École Les Oliviers",
            network=IPv4Network("10.0.0.0/22"),
            buildings=(Building("Bâtiment d'enseignement"), Building("Gymnase")),
            departments=(
                Department(
                    "Classes", 120, vlan_id=10, dhcp=True,
                    building="Bâtiment d'enseignement",
                ),
                Department(
                    "Administration", 25, vlan_id=20,
                    building="Bâtiment d'enseignement",
                ),
                Department("Vestiaires", 40, vlan_id=30, dhcp=True, building="Gymnase"),
            ),
        ),
        "hotel": NetworkProject(
            name="Hôtel Bellevue",
            network=IPv4Network("172.16.0.0/23"),
            buildings=(Building("Bâtiment principal"),),
            departments=(
                Department("Réception", 15, vlan_id=10, building="Bâtiment principal"),
                Department(
                    "Chambres — étage 1", 80, vlan_id=20, dhcp=True,
                    building="Bâtiment principal",
                ),
                Department(
                    "Chambres — étage 2", 80, vlan_id=30, dhcp=True,
                    building="Bâtiment principal",
                ),
                Department(
                    "Restaurant", 30, vlan_id=40, dhcp=True,
                    building="Bâtiment principal",
                ),
            ),
        ),
    }
