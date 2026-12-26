"""Composants visuels réutilisables : cartes, statistiques, formats FR."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from ui import icons

# Couleurs attribuées aux services, dans l'ordre d'affichage du plan.
SERVICE_COLORS: tuple[str, ...] = (
    "#3B82F6",  # bleu
    "#22C55E",  # vert
    "#F59E0B",  # orange
    "#A855F7",  # violet
    "#06B6D4",  # cyan
    "#EC4899",  # rose
    "#EAB308",  # jaune
    "#14B8A6",  # sarcelle
    "#F97316",  # orange vif
    "#8B5CF6",  # violet clair
)

ACCENT = "#3E9BE0"
MUTED_ICON = "#6FA8DC"


def service_color(index: int) -> str:
    """Couleur du service numéro ``index`` (boucle sur la palette)."""
    return SERVICE_COLORS[index % len(SERVICE_COLORS)]


def format_percent(value: float) -> str:
    """Pourcentage au format français, ex. ``93,8 %``."""
    return f"{value:.1f} %".replace(".", ",")


def format_number(value: int) -> str:
    """Entier avec espaces de milliers, ex. ``1 000 000``."""
    return f"{value:,}".replace(",", " ")


def icon_label(name: str, size: int = 24, color: str | None = ACCENT) -> QLabel:
    """QLabel affichant une icône SVG recolorée."""
    label = QLabel()
    label.setPixmap(icons.pixmap(name, size, color))
    label.setFixedSize(size, size)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return label


class Card(QFrame):
    """Carte sombre à coins arrondis, avec en-tête optionnel."""

    def __init__(
        self,
        title: str | None = None,
        icon: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(16, 12, 16, 14)
        self.root.setSpacing(9)
        if title is not None:
            header = QHBoxLayout()
            header.setSpacing(10)
            if icon:
                header.addWidget(icon_label(icon, 22))
            label = QLabel(title)
            label.setObjectName("CardTitle")
            header.addWidget(label)
            header.addStretch(1)
            self.header = header
            self.root.addLayout(header)
        else:
            self.header = None

    def add(self, widget: QWidget) -> QWidget:
        """Ajoute un widget au corps de la carte et le retourne."""
        self.root.addWidget(widget)
        return widget

    def add_layout(self, layout: QHBoxLayout | QVBoxLayout) -> None:
        self.root.addLayout(layout)


class StatCard(QFrame):
    """Petite carte statistique : icône, grande valeur, légende."""

    def __init__(
        self,
        icon: str,
        value: str,
        caption: str,
        icon_color: str = MUTED_ICON,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(14)
        self._icon = icon_label(icon, 38, icon_color)
        layout.addWidget(self._icon)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("BigStat")
        texts.addWidget(self.value_label)
        self.caption_label = QLabel(caption)
        self.caption_label.setObjectName("StatCaption")
        texts.addWidget(self.caption_label)
        layout.addLayout(texts)
        layout.addStretch(1)

    def set_value(self, value: str, caption: str | None = None) -> None:
        self.value_label.setText(value)
        if caption is not None:
            self.caption_label.setText(caption)


class StatusCard(QFrame):
    """Carte de validité du plan : pastille ✔ verte ou ✖ rouge."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        ok: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("StatCard")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(14)
        self._icon = QLabel()
        self._icon.setFixedSize(40, 40)
        layout.addWidget(self._icon)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("StatTitle")
        texts.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("StatCaption")
        texts.addWidget(self.subtitle_label)
        layout.addLayout(texts)
        layout.addStretch(1)
        self.set_status(title, subtitle, ok)

    def set_status(self, title: str, subtitle: str, ok: bool = True) -> None:
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)
        if ok:
            self._icon.setPixmap(icons.pixmap("check-filled", 40))
        else:
            self._icon.setPixmap(icons.pixmap("check", 40, "#F87171"))


def error_label(parent: QWidget | None = None) -> QLabel:
    """Étiquette d'erreur rouge, masquée par défaut."""
    label = QLabel(parent)
    label.setObjectName("ErrorLabel")
    label.setWordWrap(True)
    label.hide()
    return label


def pixmap_label(pixmap: QPixmap) -> QLabel:
    label = QLabel()
    label.setPixmap(pixmap)
    return label
