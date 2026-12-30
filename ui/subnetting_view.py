"""Page Subnetting (FLSM) : délègue le découpage à ``core.flsm``."""

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.explain import explain_flsm
from core.flsm import flsm_by_count, flsm_by_hosts
from core.validation import ValidationError, parse_network
from models.plan import AddressPlan, GatewayStrategy
from ui.components.cards import Card, error_label, format_number, format_percent, icon_label
from ui.components.explanation import ExplanationPanel

_MODE_COUNT = "Nombre de sous-réseaux"
_MODE_HOSTS = "Nombre d'hôtes par sous-réseau"


class SubnettingView(QWidget):
    """Découpage d'un réseau en sous-réseaux de taille identique (FLSM)."""

    plan_generated = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("layers", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Subnetting")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Divisez un réseau principal en sous-réseaux de taille identique (FLSM)")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        layout.addLayout(header)

        form_card = Card("Paramètres du découpage", "layers")
        form = QVBoxLayout()
        form.setSpacing(14)

        row1 = QHBoxLayout()
        row1.setSpacing(14)
        row1.addWidget(QLabel("Réseau principal :"))
        self.network_edit = QLineEdit()
        self.network_edit.setPlaceholderText("Ex. : 192.168.10.0/24")
        self.network_edit.setObjectName("NetworkInput")
        row1.addWidget(self.network_edit, stretch=1)
        form.addLayout(row1)

        row2 = QHBoxLayout()
        row2.setSpacing(14)
        row2.addWidget(QLabel("Mode :"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([_MODE_COUNT, _MODE_HOSTS])
        row2.addWidget(self.mode_combo, stretch=1)
        row2.addWidget(QLabel("Valeur :"))
        self.value_spin = QSpinBox()
        self.value_spin.setRange(1, 1_000_000)
        self.value_spin.setValue(4)
        self.value_spin.setMinimumWidth(150)
        row2.addWidget(self.value_spin)
        form.addLayout(row2)

        row3 = QHBoxLayout()
        row3.setSpacing(14)
        row3.addWidget(QLabel("Passerelle :"))
        self.strategy_combo = QComboBox()
        for strategy in GatewayStrategy:
            self.strategy_combo.addItem(strategy.value, strategy)
        row3.addWidget(self.strategy_combo, stretch=1)
        self.count_checkbox = QCheckBox("Compter la passerelle en supplément")
        self.count_checkbox.setChecked(True)
        row3.addWidget(self.count_checkbox)
        form.addLayout(row3)

        buttons = QHBoxLayout()
        self.generate_button = QPushButton("Générer les sous-réseaux")
        self.generate_button.setObjectName("PrimaryButton")
        self.generate_button.clicked.connect(self.generate)
        buttons.addWidget(self.generate_button)
        buttons.addStretch(1)
        form.addLayout(buttons)

        form_card.root.addLayout(form)
        layout.addWidget(form_card)

        self.error = error_label()
        layout.addWidget(self.error)

        result_card = Card("Sous-réseaux générés", "table")
        self.result_table = QTableWidget(0, 6)
        self.result_table.setHorizontalHeaderLabels(
            [
                "Sous-réseau",
                "Réseau attribué",
                "Masque",
                "Passerelle",
                "Plage utilisable",
                "Adresses utilisables",
            ]
        )
        self.result_table.verticalHeader().setVisible(False)
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.result_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header_view = self.result_table.horizontalHeader()
        header_view.setMinimumSectionSize(110)
        header_view.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        for column, width in enumerate((160, 185, 180, 170, 280, 200)):
            self.result_table.setColumnWidth(column, width)
        result_card.root.addWidget(self.result_table)
        self.stats_label = QLabel()
        self.stats_label.setObjectName("Muted")
        result_card.root.addWidget(self.stats_label)
        layout.addWidget(result_card, stretch=1)

        self.explanation_panel = ExplanationPanel()
        layout.addWidget(self.explanation_panel)

        self.plan: AddressPlan | None = None

    def generate(self) -> None:
        """Génère le plan FLSM selon le mode choisi et l'affiche."""
        try:
            parent = parse_network(self.network_edit.text())
            strategy = GatewayStrategy(self.strategy_combo.currentData())
            value = self.value_spin.value()
            mode = "hosts" if self.mode_combo.currentText() == _MODE_HOSTS else "count"
            if mode == "hosts":
                plan = flsm_by_hosts(
                    parent,
                    value,
                    strategy,
                    count_gateway=self.count_checkbox.isChecked(),
                )
            else:
                plan = flsm_by_count(parent, value, strategy)
        except ValidationError as error:
            self.error.setText(str(error))
            self.error.show()
            self.explanation_panel.set_text(None)
            return
        self.error.hide()
        self.plan = plan
        self._fill(plan)
        self.explanation_panel.set_text(
            explain_flsm(
                plan,
                mode=mode,
                value=value,
                strategy=strategy,
                count_gateway=self.count_checkbox.isChecked(),
            )
        )
        self.plan_generated.emit(plan)

    def _fill(self, plan: AddressPlan) -> None:
        table = self.result_table
        table.setRowCount(len(plan.subnets))
        for index, planned in enumerate(plan.subnets):
            subnet, details = planned.subnet, planned.details
            gateway = str(subnet.gateway) if subnet.gateway else "—"
            values = [
                subnet.name,
                str(subnet.network),
                str(details.netmask),
                gateway,
                f"{details.first_usable} – {details.last_usable}",
                format_number(details.usable_hosts),
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                if column > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                table.setItem(index, column, item)
            table.setRowHeight(index, 36)
        table.resizeColumnsToContents()
        self.stats_label.setText(
            f"{len(plan.subnets)} sous-réseaux · "
            f"{format_number(plan.allocated_addresses)}/{format_number(plan.parent.num_addresses)} "
            f"adresses allouées ({format_percent(plan.utilization)})"
        )
