"""Page VLSM Planner — la vue de la maquette « Planificateur VLSM ».

La page demande un réseau principal et les besoins des services, puis
délègue entièrement le calcul à ``core.vlsm`` (ou ``core.flsm`` si la
méthode FLSM est choisie). Aucun calcul réseau n'est fait ici.
"""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.advice import plan_advice
from core.flsm import flsm_for_departments
from core.subnetting import explain_planned_subnet
from core.validation import ValidationError, parse_network
from core.vlsm import plan_vlsm
from models.department import Department
from models.plan import AddressPlan
from ui import icons
from core.explain import explain_plan
from ui.components.address_map import AddressMapWidget
from ui.components.explanation import ExplanationPanel
from ui.components.cards import (
    Card,
    StatCard,
    StatusCard,
    error_label,
    format_number,
    format_percent,
    icon_label,
    service_color,
)
from ui.components.delegates import EditableCellDelegate
from ui.components.topology_widget import TopologyItem, TopologyWidget
from ui.print_report import print_plan_report
from ui.settings_view import load_defaults

# Couleur du texte des cellules modifiables (Service, Équipements).
EDITABLE_TEXT = QBrush(QColor("#DCE7F5"))

KNOWN_NETWORKS = ("192.168.10.0/24", "192.168.1.0/24", "10.0.0.0/8", "172.16.0.0/16")


def _hosts_label(count: int) -> str:
    return f"({count} hôte)" if count == 1 else f"({count} hôtes)"


class VLSMView(QWidget):
    """Planificateur VLSM : besoins → plan généré par le moteur."""

    plan_generated = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.plan: AddressPlan | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 12, 24, 12)
        root.setSpacing(10)

        root.addLayout(self._header())
        root.addWidget(self._network_card())
        self.error = error_label()
        root.addWidget(self.error)
        root.addWidget(self._needs_card())

        util_card = Card("Utilisation de l'espace d'adressage", "chart")
        util_row = QHBoxLayout()
        util_row.setSpacing(16)
        self.util_bar = QProgressBar()
        self.util_bar.setObjectName("UtilBar")
        self.util_bar.setRange(0, 1000)
        self.util_bar.setValue(0)
        self.util_bar.setTextVisible(False)
        util_row.addWidget(self.util_bar, stretch=1)
        self.percent_label = QLabel("—")
        self.percent_label.setObjectName("PercentLabel")
        util_row.addWidget(self.percent_label)
        util_card.root.addLayout(util_row)
        self.util_info = QLabel()
        self.util_info.setObjectName("Muted")
        util_card.root.addWidget(self.util_info)
        self.address_map = AddressMapWidget()
        util_card.root.addWidget(self.address_map)
        self.advice_label = QLabel()
        self.advice_label.setObjectName("Muted")
        self.advice_label.setWordWrap(True)
        util_card.root.addWidget(self.advice_label)
        self.explanation_panel = ExplanationPanel()
        util_card.root.addWidget(self.explanation_panel)
        root.addWidget(util_card)

        stats = QHBoxLayout()
        stats.setSpacing(14)
        self.subnets_stat = StatCard("share", "—", "Sous-réseaux")
        self.hosts_stat = StatCard("monitor", "—", "Équipements")
        self.status_card = StatusCard("Aucun plan", "En attente de génération", ok=False)
        self.percent_stat = StatCard("pie", "—", "Du bloc utilisé")
        for card in (self.subnets_stat, self.hosts_stat, self.status_card, self.percent_stat):
            stats.addWidget(card, stretch=1)
        root.addLayout(stats)

        bottom = QHBoxLayout()
        bottom.setSpacing(14)
        topo_card = Card("Topologie suggérée", "users")
        self.topology_widget = TopologyWidget()
        topo_card.root.addWidget(self.topology_widget)
        bottom.addWidget(topo_card, stretch=2)

        resume_card = Card("Résumé du plan", "file-text")
        self.summary_labels: list[QLabel] = []
        for _ in range(4):
            line = QHBoxLayout()
            line.setSpacing(9)
            check = QLabel()
            check.setPixmap(icons.pixmap("check-filled", 18))
            check.setFixedSize(18, 18)
            line.addWidget(check)
            text = QLabel("—")
            text.setWordWrap(True)
            line.addWidget(text, stretch=1)
            self.summary_labels.append(text)
            resume_card.root.addLayout(line)
        resume_card.root.addStretch(1)
        self.print_button = QPushButton("Imprimer le rapport")
        self.print_button.setObjectName("OutlineButton")
        self.print_button.setIcon(icons.qicon("printer", "#7DB8F7", 20))
        self.print_button.setIconSize(icons.pixmap("printer", 20).size())
        self.print_button.clicked.connect(self._print_report)
        resume_card.root.addWidget(self.print_button)
        bottom.addWidget(resume_card, stretch=1)
        root.addLayout(bottom, stretch=1)


        self._append_row()
        self._reset_initial_state()

    # -- construction des zones ------------------------------------------
    def _header(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        layout.setSpacing(18)
        layout.addWidget(icon_label("share", 58, "#2E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Planificateur VLSM")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Concevez automatiquement votre plan d'adressage IPv4")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        layout.addLayout(texts)
        layout.addStretch(1)
        # Illustration décorative (remplaçable) : assets/illustrations/header_network.svg
        illustration_path = (
            icons.ICONS_DIR.parent / "illustrations" / "header_network.svg"
        )
        illustration = QLabel()
        illustration.setPixmap(icons.render_svg_file(illustration_path, 262, 90))
        illustration.setFixedSize(262, 90)
        layout.addWidget(illustration, alignment=Qt.AlignmentFlag.AlignVCenter)
        return layout

    def _network_card(self) -> Card:
        card = Card("Réseau principal", "layers")
        row = QHBoxLayout()
        row.setSpacing(16)
        row.addWidget(icon_label("share", 22))
        self.network_combo = QComboBox()
        self.network_combo.setEditable(True)
        self.network_combo.addItems(KNOWN_NETWORKS)
        self.network_combo.setCurrentIndex(-1)
        self.network_combo.setPlaceholderText("Ex. : 192.168.10.0/24")
        self.network_combo.setMinimumWidth(300)
        row.addWidget(self.network_combo, stretch=1)

        row.addWidget(icon_label("gear", 22))
        method_label = QLabel("Méthode :")
        row.addWidget(method_label)
        self.method_combo = QComboBox()
        self.method_combo.addItems(["VLSM", "FLSM"])
        self.method_combo.setMinimumWidth(200)
        row.addWidget(self.method_combo, stretch=1)

        self.generate_button = QPushButton("Générer le plan")
        self.generate_button.setObjectName("PrimaryButton")
        self.generate_button.setIcon(icons.qicon("play", "#FFFFFF", 18))
        self.generate_button.setIconSize(icons.pixmap("play", 18).size())
        self.generate_button.setMinimumWidth(260)
        self.generate_button.clicked.connect(self.generate)
        row.addWidget(self.generate_button)
        card.root.addLayout(row)
        return card

    def _needs_card(self) -> Card:
        card = Card("Besoins des sous-réseaux", "table")
        self.add_button = QPushButton("Ajouter un service")
        self.add_button.setObjectName("GhostButton")
        self.add_button.setIcon(icons.qicon("plus", "#7FA8D0", 16))
        self.add_button.clicked.connect(self.add_row)
        card.header.addWidget(self.add_button)
        self.remove_button = QPushButton()
        self.remove_button.setObjectName("GhostButton")
        self.remove_button.setIcon(icons.qicon("trash", "#7FA8D0", 16))
        self.remove_button.setToolTip("Retirer la ligne sélectionnée")
        self.remove_button.clicked.connect(self.remove_row)
        card.header.addWidget(self.remove_button)

        self.needs_table = QTableWidget(0, 6)
        self.needs_table.setObjectName("NeedsTable")
        self.needs_table.setHorizontalHeaderLabels(
            [
                "Service",
                "Équipements",
                "Passerelle",
                "Sous-réseau attribué",
                "Masque",
                "Plage utilisable",
            ]
        )
        self.needs_table.verticalHeader().setVisible(False)
        self.needs_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectItems
        )
        # Éditeur de cellule lisible : sans ce délégué, le padding du QSS
        # global tronque le texte pendant la saisie (voir delegates.py).
        self.needs_table.setItemDelegate(EditableCellDelegate(self.needs_table))
        first_header = self.needs_table.horizontalHeaderItem(0)
        if first_header is not None:
            first_header.setTextAlignment(
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
            )
        header = self.needs_table.horizontalHeader()
        for column, width in enumerate((175, 125, 155, 195, 185)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Interactive)
            self.needs_table.setColumnWidth(column, width)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        card.root.addWidget(self.needs_table)
        return card

    # -- édition des besoins ----------------------------------------------
    def _set_needs(self, needs: list[tuple[str, int]]) -> None:
        self.needs_table.setRowCount(0)
        for name, hosts in needs:
            self._append_row(name, str(hosts))

    def _append_row(self, name: str = "", hosts: str = "") -> None:
        table = self.needs_table
        row = table.rowCount()
        table.insertRow(row)
        table.setRowHeight(row, 35)
        name_item = QTableWidgetItem(name)
        name_item.setForeground(EDITABLE_TEXT)
        name_item.setIcon(icons.dot_pixmap(service_color(row)))
        table.setItem(row, 0, name_item)
        hosts_item = QTableWidgetItem(hosts)
        hosts_item.setForeground(EDITABLE_TEXT)
        hosts_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        table.setItem(row, 1, hosts_item)
        for column in range(2, 6):
            item = QTableWidgetItem("")
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            table.setItem(row, column, item)

    def add_row(self) -> None:
        self._append_row()
        last = self.needs_table.rowCount() - 1
        self.needs_table.setCurrentCell(last, 0)
        self.needs_table.editItem(self.needs_table.item(last, 0))

    def remove_row(self) -> None:
        table = self.needs_table
        if table.rowCount() <= 1:
            return
        row = table.currentRow()
        table.removeRow(row if row >= 0 else table.rowCount() - 1)

    def _read_needs(self) -> list[Department]:
        departments: list[Department] = []
        table = self.needs_table
        for row in range(table.rowCount()):
            name_item = table.item(row, 0)
            hosts_item = table.item(row, 1)
            name = name_item.text().strip() if name_item else ""
            hosts_text = hosts_item.text().strip() if hosts_item else ""
            if not name and not hosts_text:
                continue
            if not name:
                raise ValidationError("Chaque service doit avoir un nom.")
            try:
                hosts = int(hosts_text)
            except ValueError:
                raise ValidationError(
                    f"Nombre d'équipements invalide pour « {name} » : « {hosts_text} »."
                ) from None
            departments.append(Department(name, hosts))
        if not departments:
            raise ValidationError("Ajoutez au moins un département.")
        return departments

    # -- génération --------------------------------------------------------
    def generate(self) -> None:
        """Génère le plan via le moteur et rafraîchit toute la page."""
        try:
            parent = parse_network(self.network_combo.currentText())
            departments = self._read_needs()
            strategy, count_gateway = load_defaults()
            if self.method_combo.currentText() == "FLSM":
                plan = flsm_for_departments(
                    parent, departments, strategy, count_gateway=count_gateway
                )
            else:
                plan = plan_vlsm(
                    parent, departments, strategy, count_gateway=count_gateway
                )
        except (ValidationError, ValueError) as error:
            self._show_error(str(error))
            return
        self.error.hide()
        self.plan = plan
        self.explanation_panel.set_text(
            explain_plan(plan, strategy=strategy, count_gateway=count_gateway)
        )
        self._fill_table(plan)
        self._fill_stats(plan)
        self.topology_widget.set_subnets(
            [
                TopologyItem(
                    planned.subnet.name,
                    str(planned.subnet.network),
                    _hosts_label(planned.requested_hosts or planned.details.usable_hosts),
                    service_color(index),
                )
                for index, planned in enumerate(plan.subnets)
            ]
        )
        self._fill_summary(plan)
        self.plan_generated.emit(plan)

    def _show_error(self, message: str) -> None:
        self.error.setText(message)
        self.error.show()
        self._clear_results("Plan invalide", "Corrigez la saisie")

    def _reset_initial_state(self) -> None:
        """État vide au démarrage : aucune donnée pré-remplie."""
        self.error.hide()
        self._clear_results(
            "Aucun plan",
            "Saisissez un réseau et vos besoins, puis « Générer le plan »",
        )

    def _clear_results(self, status_title: str, status_subtitle: str) -> None:
        self.plan = None
        self.util_bar.setValue(0)
        self.percent_label.setText("—")
        self.util_info.setText("")
        self.subnets_stat.set_value("—")
        self.hosts_stat.set_value("—")
        self.percent_stat.set_value("—")
        self.status_card.set_status(status_title, status_subtitle, ok=False)
        table = self.needs_table
        for row in range(table.rowCount()):
            for column in range(2, 6):
                item = table.item(row, column)
                if item:
                    item.setText("")
        self.topology_widget.set_subnets([])
        self.address_map.set_plan(None)
        self.advice_label.setText("")
        self.explanation_panel.set_text(None)
        for label in self.summary_labels:
            label.setText("—")

    def _fill_table(self, plan: AddressPlan) -> None:
        table = self.needs_table
        rows = [
            (
                planned.subnet.name,
                str(planned.requested_hosts),
                str(planned.subnet.gateway) if planned.subnet.gateway else "—",
                str(planned.subnet.network),
                str(planned.details.netmask),
                f"{planned.details.first_usable} – {planned.details.last_usable}",
            )
            for planned in plan.subnets
        ]
        table.setRowCount(len(rows))
        for index, values in enumerate(rows):
            table.setRowHeight(index, 35)
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column == 0:
                    item.setForeground(EDITABLE_TEXT)
                    item.setIcon(icons.dot_pixmap(service_color(index)))
                    item.setToolTip(explain_planned_subnet(plan.subnets[index]))
                elif column == 1:
                    item.setForeground(EDITABLE_TEXT)
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                elif column in (2, 3, 4):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setFlags(
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    )
                else:
                    item.setFlags(
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    )
                table.setItem(index, column, item)

    def _fill_stats(self, plan: AddressPlan) -> None:
        percent = format_percent(plan.utilization)
        self.util_bar.setValue(int(round(plan.utilization * 10)))
        self.percent_label.setText(percent)
        self.util_info.setText(
            f"Réseau : {plan.parent}    |    "
            f"{format_number(plan.parent.num_addresses)} adresses totales"
        )
        self.subnets_stat.set_value(str(len(plan.subnets)))
        total_hosts = sum(
            planned.requested_hosts or 0 for planned in plan.subnets
        )
        self.hosts_stat.set_value(format_number(total_hosts))
        self.status_card.set_status("Aucun chevauchement", "Plan valide", ok=True)
        self.percent_stat.set_value(percent)
        self.address_map.set_plan(plan)
        self.advice_label.setText(
            "\n".join(f"• {item}" for item in plan_advice(plan))
        )

    def _fill_summary(self, plan: AddressPlan) -> None:
        optimized = (
            "Plan d'adressage optimisé par VLSM"
            if plan.method == "VLSM"
            else "Sous-réseaux de taille identique (FLSM)"
        )
        texts = [
            f"Réseau principal : {plan.parent}",
            f"{len(plan.subnets)} sous-réseaux générés avec succès",
            "Aucune plage en conflit",
            optimized,
        ]
        for label, text in zip(self.summary_labels, texts):
            label.setText(text)

    def _print_report(self) -> None:
        print_plan_report(self, self.plan)
