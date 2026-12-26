"""Page Paramètres et accès aux réglages par défaut des planificateurs."""

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from models.plan import GatewayStrategy
from ui.components.cards import Card, icon_label

ORGANIZATION = "NockiDevTech"
APPLICATION = "IP Architect"
KEY_STRATEGY = "gateway_strategy"
KEY_COUNT_GATEWAY = "count_gateway"


def load_defaults() -> tuple[GatewayStrategy, bool]:
    """Stratégie de passerelle et comptage passerelle enregistrés."""
    settings = QSettings(ORGANIZATION, APPLICATION)
    raw = settings.value(KEY_STRATEGY, GatewayStrategy.FIRST.value)
    try:
        strategy = GatewayStrategy(str(raw))
    except ValueError:
        strategy = GatewayStrategy.FIRST
    count_gateway = settings.value(KEY_COUNT_GATEWAY, True, type=bool)
    return strategy, bool(count_gateway)


def save_defaults(strategy: GatewayStrategy, count_gateway: bool) -> None:
    """Enregistre les réglages des planificateurs (stockage local)."""
    settings = QSettings(ORGANIZATION, APPLICATION)
    settings.setValue(KEY_STRATEGY, strategy.value)
    settings.setValue(KEY_COUNT_GATEWAY, count_gateway)


class SettingsView(QWidget):
    """Réglages par défaut appliqués aux prochains plans générés."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("gear", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Paramètres")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Réglages par défaut des planificateurs VLSM et FLSM")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        layout.addLayout(header)

        card = Card("Planification", "gear")
        layout.addWidget(card)

        form = QVBoxLayout()
        form.setSpacing(14)
        row = QHBoxLayout()
        row.setSpacing(12)
        label = QLabel("Passerelle par défaut :")
        self.strategy_combo = self._strategy_combo()
        row.addWidget(label)
        row.addWidget(self.strategy_combo)
        row.addStretch(1)
        form.addLayout(row)

        self.count_checkbox = QCheckBox(
            "Compter la passerelle en supplément des équipements"
        )
        self.count_checkbox.setChecked(load_defaults()[1])
        form.addWidget(self.count_checkbox)

        note = QLabel(
            "Ces réglages s'appliquent aux prochains plans générés. "
            "Ils sont conservés localement sur cet ordinateur."
        )
        note.setObjectName("HintLabel")
        note.setWordWrap(True)
        form.addWidget(note)

        buttons = QHBoxLayout()
        self.save_button = QPushButton("Enregistrer les paramètres")
        self.save_button.setObjectName("PrimaryButton")
        self.save_button.clicked.connect(self._save)
        buttons.addWidget(self.save_button)
        self.saved_label = QLabel("Paramètres enregistrés.")
        self.saved_label.setObjectName("SuccessLabel")
        self.saved_label.hide()
        buttons.addWidget(self.saved_label)
        buttons.addStretch(1)
        form.addLayout(buttons)

        card.root.addLayout(form)
        layout.addStretch(1)

    @staticmethod
    def _strategy_combo() -> QComboBox:
        combo = QComboBox()
        for strategy in GatewayStrategy:
            combo.addItem(strategy.value, strategy)
        combo.setCurrentIndex(
            list(GatewayStrategy).index(load_defaults()[0])
        )
        combo.setMinimumWidth(280)
        return combo

    def _save(self) -> None:
        strategy = GatewayStrategy(self.strategy_combo.currentData())
        save_defaults(strategy, self.count_checkbox.isChecked())
        self.saved_label.show()
