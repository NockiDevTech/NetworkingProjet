"""Page Dashboard : raccourcis vers les outils et résumé du plan courant."""

from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from models.plan import AddressPlan
from ui import icons
from ui.components.cards import Card, format_number, format_percent, icon_label

TOOLS: tuple[tuple[str, str, str, str], ...] = (
    ("ipv4", "calculator", "Calculateur IPv4", "Réseau, broadcast, masque, classe…"),
    ("ipv6", "globe", "Calculateur IPv6", "Forme canonique, préfixe, type d'adresse…"),
    ("subnetting", "layers", "Subnetting (FLSM)", "Sous-réseaux de taille identique."),
    ("vlsm", "share", "VLSM Planner", "Un bloc adapté à chaque service."),
    ("topology", "topology", "Topologie réseau", "Le schéma du plan en cours."),
    ("designer", "topology", "Concepteur de topologie", "Dessinez et reliez vos équipements."),
    ("routing", "route", "Planificateur de routage", "Routes statiques et inter-VLAN."),
    ("reports", "file-text", "Rapports", "Résumé et exports du plan."),
)


class ToolCard(QFrame):
    """Tuile cliquable du dashboard (icône, titre, description)."""

    clicked = Signal()

    def __init__(self, icon: str, title: str, description: str) -> None:
        super().__init__()
        self.setObjectName("ToolCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(134)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 14)
        layout.setSpacing(7)
        icon_label_widget = QLabel()
        icon_label_widget.setPixmap(icons.pixmap(icon, 40, "#3E9BE0"))
        icon_label_widget.setFixedSize(40, 40)
        layout.addWidget(icon_label_widget, alignment=Qt.AlignmentFlag.AlignCenter)
        title_label = QLabel(title)
        title_label.setObjectName("ToolCardTitle")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        caption = QLabel(description)
        caption.setObjectName("Muted")
        caption.setWordWrap(True)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(caption)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class DashboardView(QWidget):
    """Accueil de l'application (le VLSM Planner s'ouvre au démarrage)."""

    navigate = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(16)
        header.addWidget(icon_label("home", 46, "#3E9BE0"))
        texts = QVBoxLayout()
        texts.setSpacing(2)
        title = QLabel("Dashboard")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Planifiez, calculez et optimisez vos plans d'adressage IP")
        subtitle.setObjectName("PageSubtitle")
        texts.addWidget(title)
        texts.addWidget(subtitle)
        header.addLayout(texts)
        header.addStretch(1)
        layout.addLayout(header)

        tools_card = Card("Outils de planification", "share")
        grid = QVBoxLayout()
        grid.setSpacing(14)
        for start in range(0, len(TOOLS), 3):
            row = QHBoxLayout()
            row.setSpacing(14)
            for key, icon, title_text, description in TOOLS[start : start + 3]:
                tool = ToolCard(icon, title_text, description)
                tool.clicked.connect(
                    lambda k=key: self.navigate.emit(k)
                )
                row.addWidget(tool, stretch=1)
            grid.addLayout(row)
        tools_card.root.addLayout(grid)
        layout.addWidget(tools_card)

        project_card = Card("Projet en cours", "folder")
        self.project_label = QLabel()
        self.project_label.setWordWrap(True)
        project_card.root.addWidget(self.project_label)
        layout.addWidget(project_card)
        layout.addStretch(1)

        self.set_plan(None)

    def set_plan(self, plan: AddressPlan | None) -> None:
        """Résumé réel du plan courant (aucune donnée fictive)."""
        if plan is None or not plan.subnets:
            self.project_label.setText(
                "Aucun plan généré pour le moment. Ouvrez le VLSM Planner "
                "pour concevoir votre premier plan d'adressage."
            )
            return
        total_hosts = sum(p.requested_hosts or 0 for p in plan.subnets)
        self.project_label.setText(
            f"Réseau principal : {plan.parent} · Méthode : {plan.method} · "
            f"{len(plan.subnets)} sous-réseaux · "
            f"{format_number(total_hosts)} équipements · "
            f"{format_percent(plan.utilization)} du bloc utilisé."
        )
