"""Page Calculateur IPv4 : délègue tout le calcul à ``core.ipv4``."""

from PySide6.QtCore import Signal, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.explain import explain_ipv4
from core.ipv4 import analyze
from core.validation import ValidationError
from ui.components.cards import Card, error_label, format_number, icon_label
from ui.components.explanation import ExplanationPanel


class CalculatorIPv4View(QWidget):
    """Saisie d'une adresse IPv4 et affichage de ses caractéristiques."""

    navigate_ipv6 = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("calculator", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Calculateur IPv4")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Analysez une adresse IPv4 et le réseau auquel elle appartient")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        link = QPushButton("Calculateur IPv6 →")
        link.setObjectName("GhostButton")
        link.clicked.connect(self.navigate_ipv6.emit)
        header.addWidget(link)
        layout.addLayout(header)

        form_card = Card("Adresse à analyser", "calculator")
        form = QHBoxLayout()
        form.setSpacing(14)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Ex. : 192.168.1.10/24")
        self.input_edit.setObjectName("AddressInput")
        self.input_edit.returnPressed.connect(self.analyze)
        form.addWidget(self.input_edit, stretch=1)
        self.analyze_button = QPushButton("Analyser")
        self.analyze_button.setObjectName("PrimaryButton")
        self.analyze_button.clicked.connect(self.analyze)
        form.addWidget(self.analyze_button)
        form_card.root.addLayout(form)
        hint = QLabel(
            "Formats acceptés : « IP », « IP/préfixe », « IP/masque » ou "
            "« IP masque ». Sans préfixe, il est déduit de la classe (A = /8, B = /16, C = /24)."
        )
        hint.setObjectName("HintLabel")
        hint.setWordWrap(True)
        form_card.root.addWidget(hint)
        layout.addWidget(form_card)

        self.error = error_label()
        layout.addWidget(self.error)

        result_card = Card("Résultats du calcul", "table")
        self.result_table = QTableWidget(0, 2)
        self.result_table.setHorizontalHeaderLabels(["Caractéristique", "Valeur"])
        self.result_table.verticalHeader().setVisible(False)
        self.result_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.result_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        header_view = self.result_table.horizontalHeader()
        header_view.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header_view.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        result_card.root.addWidget(self.result_table)
        layout.addWidget(result_card, stretch=1)

        self.explanation_panel = ExplanationPanel()
        layout.addWidget(self.explanation_panel)


    def analyze(self) -> None:
        """Lance le moteur IPv4 sur la saisie et affiche le résultat."""
        try:
            details = analyze(self.input_edit.text())
        except ValidationError as error:
            self.error.setText(str(error))
            self.error.show()
            self.explanation_panel.set_text(None)
            return
        self.error.hide()
        prefix = f"/{details.prefix}"
        if details.prefix_assumed:
            prefix += " (déduit de la classe)"
        broadcast = (
            str(details.broadcast)
            if details.broadcast is not None
            else "Aucune (/31 ou /32)"
        )
        rows = [
            ("Adresse IP", str(details.address)),
            ("Adresse réseau", str(details.network_address)),
            ("Adresse broadcast", broadcast),
            ("Masque décimal", str(details.netmask)),
            ("Masque binaire", details.netmask_binary),
            ("Préfixe CIDR", prefix),
            ("Nombre d'adresses", format_number(details.total_addresses)),
            ("Adresses utilisables", format_number(details.usable_hosts)),
            ("Première adresse utilisable", str(details.first_usable)),
            ("Dernière adresse utilisable", str(details.last_usable)),
            ("Classe historique", details.address_class),
            ("Type d'adresse", details.address_type.value),
        ]
        self._fill(rows)
        self.explanation_panel.set_text(explain_ipv4(details))

    def _fill(self, rows: list[tuple[str, str]]) -> None:
        self.result_table.setRowCount(len(rows))
        for index, (label, value) in enumerate(rows):
            self.result_table.setItem(index, 0, QTableWidgetItem(label))
            value_item = QTableWidgetItem(value)
            value_item.setTextAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
            self.result_table.setItem(index, 1, value_item)
            self.result_table.setRowHeight(index, 34)
