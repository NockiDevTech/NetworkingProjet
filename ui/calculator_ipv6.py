"""Page Calculateur IPv6 : délègue tout le calcul à ``core.ipv6``."""

from PySide6.QtCore import Signal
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

from core.explain import explain_ipv6
from core.ipv6 import analyze
from core.validation import ValidationError
from ui.components.cards import Card, error_label, format_number, icon_label
from ui.components.explanation import ExplanationPanel


class CalculatorIPv6View(QWidget):
    """Saisie d'une adresse IPv6 et affichage de ses caractéristiques."""

    navigate_ipv4 = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("globe", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Calculateur IPv6")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Analysez une adresse IPv6 : forme canonique, bloc et type")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        link = QPushButton("← Calculateur IPv4")
        link.setObjectName("GhostButton")
        link.clicked.connect(self.navigate_ipv4.emit)
        header.addWidget(link)
        layout.addLayout(header)

        form_card = Card("Adresse à analyser", "globe")
        form = QHBoxLayout()
        form.setSpacing(14)
        self.input_edit = QLineEdit()
        self.input_edit.setPlaceholderText("Ex. : 2001:db8::1/64")
        self.input_edit.setObjectName("AddressInput")
        self.input_edit.returnPressed.connect(self.analyze)
        form.addWidget(self.input_edit, stretch=1)
        self.analyze_button = QPushButton("Analyser")
        self.analyze_button.setObjectName("PrimaryButton")
        self.analyze_button.clicked.connect(self.analyze)
        form.addWidget(self.analyze_button)
        form_card.root.addLayout(form)
        hint = QLabel(
            "Formats acceptés : « adresse » ou « adresse/préfixe » (0 à 128). "
            "Sans préfixe, un /128 (hôte unique) est supposé."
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
        """Lance le moteur IPv6 sur la saisie et affiche le résultat."""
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
            prefix += " (supposé : hôte unique)"
        rows = [
            ("Adresse canonique (compressée)", details.canonical),
            ("Adresse décompressée", details.expanded),
            ("Adresse réseau", str(details.network_address)),
            ("Préfixe CIDR", prefix),
            ("Nombre d'adresses du bloc", format_number(details.total_addresses)),
            ("Première adresse du bloc", str(details.first_address)),
            ("Dernière adresse du bloc", str(details.last_address)),
            ("Type d'adresse", details.address_type.value),
        ]
        self._fill(rows)
        self.explanation_panel.set_text(explain_ipv6(details))

    def _fill(self, rows: list[tuple[str, str]]) -> None:
        self.result_table.setRowCount(len(rows))
        for index, (label, value) in enumerate(rows):
            self.result_table.setItem(index, 0, QTableWidgetItem(label))
            self.result_table.setItem(index, 1, QTableWidgetItem(value))
            self.result_table.setRowHeight(index, 34)
