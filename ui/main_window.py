"""Fenêtre principale d'IP Architect : navigation latérale + pages.

Aucun calcul réseau ici : la fenêtre branche les vues entre elles et
propage le plan courant (émis par le VLSM Planner et le Subnetting)
vers le Dashboard, la Topologie et les Rapports.
"""

import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from models.plan import AddressPlan
from ui import icons
from ui.dashboard import DashboardView
from ui.calculator_ipv4 import CalculatorIPv4View
from ui.calculator_ipv6 import CalculatorIPv6View
from ui.network_planner_view import NetworkPlannerView
from ui.reports import ReportsView
from ui.settings_view import SettingsView
from ui.subnetting_view import SubnettingView
from ui.topology import TopologyView
from ui.vlsm_view import VLSMView

APP_VERSION = "1.0.0"
STYLESHEET = (
    Path(__file__).resolve().parent.parent / "assets" / "styles" / "app.qss"
)

# (clé interne, libellé affiché, icône) — ordre de la maquette.
NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("dashboard", "Dashboard", "home"),
    ("ipv4", "Calculateur IPv4", "calculator"),
    ("subnetting", "Subnetting", "layers"),
    ("vlsm", "VLSM Planner", "share"),
    ("planner", "Network Planner", "building"),
    ("topology", "Topologie", "topology"),
    ("reports", "Rapports", "file-text"),
    ("settings", "Paramètres", "gear"),
)

PAGE_ORDER: tuple[str, ...] = (
    "dashboard",
    "ipv4",
    "ipv6",
    "subnetting",
    "vlsm",
    "planner",
    "topology",
    "reports",
    "settings",
)

PHASE5_MESSAGE = (
    "La persistance des projets (SQLite) et les exports arriveront "
    "en Phase 5. Votre plan en cours reste disponible dans l'application."
)


def apply_stylesheet() -> None:
    """Applique la feuille de style de l'application (une seule fois)."""
    app = QApplication.instance()
    if app is not None and STYLESHEET.is_file():
        app.setStyleSheet(STYLESHEET.read_text(encoding="utf-8"))


class MainWindow(QMainWindow):
    """Fenêtre principale : barre latérale, barre supérieure, pages."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        apply_stylesheet()
        self.setWindowTitle(f"IP Architect v{APP_VERSION}")
        self.setWindowIcon(icons.qicon("share", "#2E9BE0", 32))
        self.setMinimumSize(1180, 760)
        self.current_plan: AddressPlan | None = None

        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        main_layout.addWidget(self._sidebar())
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        right.addWidget(self._top_bar())
        right.addWidget(self._pages(), stretch=1)
        main_layout.addLayout(right, stretch=1)

        self._wire_views()
        self.navigate("vlsm")
        self._fit_default_size()

    # -- barre latérale ----------------------------------------------------
    def _sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(262)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(18, 20, 18, 16)
        layout.setSpacing(10)

        logo = QLabel()
        logo.setPixmap(icons.pixmap("logo", 92, "#1E9BD8"))
        logo.setFixedSize(92, 92)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_row = QHBoxLayout()
        logo_row.addStretch(1)
        logo_row.addWidget(logo)
        logo_row.addStretch(1)
        layout.addLayout(logo_row)

        title = QLabel("IP ARCHITECT")
        title.setObjectName("LogoTitle")
        font = QFont(title.font())
        font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 106)
        font.setBold(True)
        title.setFont(font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        subtitle = QLabel("Planifier • Calculer • Optimiser")
        subtitle.setObjectName("LogoSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(14)

        self.nav_buttons: dict[str, QPushButton] = {}
        for key, label, icon in NAV_ITEMS:
            button = QPushButton(label)
            button.setObjectName("NavButton")
            button.setCheckable(True)
            button.setMinimumHeight(44)
            button.setIcon(icons.qicon(icon, "#6FA8DC", 22))
            button.setIconSize(icons.pixmap(icon, 22).size())
            button.clicked.connect(lambda _checked=False, k=key: self.navigate(k))
            self.nav_buttons[key] = button
            layout.addWidget(button)

        layout.addStretch(1)
        self._conseil = self._conseil_card()
        layout.addWidget(self._conseil)

        footer = QLabel("IP Architect © 2026\nNockiDevTech")
        footer.setObjectName("SidebarFooter")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(footer)
        return sidebar

    def _conseil_card(self) -> QFrame:
        card = QFrame()
        card.setObjectName("ConseilCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 12)
        layout.setSpacing(8)
        header = QHBoxLayout()
        header.setSpacing(9)
        bulb = QLabel()
        bulb.setPixmap(icons.pixmap("bulb", 22, "#FACC15"))
        bulb.setFixedSize(22, 22)
        header.addWidget(bulb)
        title = QLabel("Conseil")
        title.setObjectName("ConseilTitle")
        header.addWidget(title)
        header.addStretch(1)
        layout.addLayout(header)
        text = QLabel(
            "Le VLSM permet d'optimiser l'utilisation de votre espace d'adressage IP."
        )
        text.setObjectName("ConseilText")
        text.setWordWrap(True)
        layout.addWidget(text)
        waves = QLabel()
        waves.setPixmap(
            icons.pixmap("waves", 220, "#1B5FA8").scaled(220, 52)
        )
        waves.setFixedHeight(52)
        self._conseil_waves = waves
        layout.addWidget(waves)
        return card

    # -- barre supérieure --------------------------------------------------
    def _top_bar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(58)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(18, 8, 18, 8)
        layout.setSpacing(14)

        folder = QLabel()
        folder.setPixmap(icons.pixmap("folder", 22, "#2E9BE0"))
        folder.setFixedSize(22, 22)
        layout.addWidget(folder)
        self.project_combo = QComboBox()
        self.project_combo.setObjectName("ProjectCombo")
        self.project_combo.addItem("Réseau Entreprise")
        self.project_combo.setMinimumWidth(180)
        layout.addWidget(self.project_combo)

        dot = QLabel()
        dot.setPixmap(icons.dot_pixmap("#22C55E", 12))
        dot.setFixedSize(12, 12)
        layout.addWidget(dot)
        local = QLabel("Projet local")
        local.setStyleSheet("color: #C7D5E8;")
        layout.addWidget(local)
        layout.addStretch(1)

        new_button = QPushButton("Nouveau projet")
        new_button.setObjectName("TopButton")
        new_button.setIcon(icons.qicon("file-text", "#3E9BE0", 18))
        new_button.clicked.connect(self._new_project)
        layout.addWidget(new_button)

        save_button = QPushButton("Enregistrer")
        save_button.setObjectName("TopButton")
        save_button.setIcon(icons.qicon("save", "#3E9BE0", 18))
        save_button.clicked.connect(self._phase5)
        layout.addWidget(save_button)

        export_button = QToolButton()
        export_button.setObjectName("TopButton")
        export_button.setText("Exporter")
        export_button.setIcon(icons.qicon("upload", "#3E9BE0", 18))
        export_button.setMinimumWidth(150)
        export_button.setToolButtonStyle(
            Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        export_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )
        menu = QMenu(export_button)
        for label_text in ("Rapport PDF", "Tableau Excel", "Données CSV"):
            action = menu.addAction(label_text)
            action.triggered.connect(self._phase5)
        export_button.setMenu(menu)
        layout.addWidget(export_button)
        return bar

    # -- pages ---------------------------------------------------------------
    def _pages(self) -> QStackedWidget:
        self.dashboard_view = DashboardView()
        self.calculator_ipv4_view = CalculatorIPv4View()
        self.calculator_ipv6_view = CalculatorIPv6View()
        self.subnetting_view = SubnettingView()
        self.vlsm_view = VLSMView()
        self.planner_view = NetworkPlannerView()
        self.topology_view = TopologyView()
        self.reports_view = ReportsView()
        self.settings_view = SettingsView()

        views = {
            "dashboard": self.dashboard_view,
            "ipv4": self.calculator_ipv4_view,
            "ipv6": self.calculator_ipv6_view,
            "subnetting": self.subnetting_view,
            "vlsm": self.vlsm_view,
            "planner": self.planner_view,
            "topology": self.topology_view,
            "reports": self.reports_view,
            "settings": self.settings_view,
        }
        self.pages = views
        self.stack = QStackedWidget()
        for key in PAGE_ORDER:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.Shape.NoFrame)
            scroll.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            )
            scroll.setWidget(views[key])
            self.stack.addWidget(scroll)
        return self.stack

    def _wire_views(self) -> None:
        self.dashboard_view.navigate.connect(self.navigate)
        self.calculator_ipv4_view.navigate_ipv6.connect(
            lambda: self.navigate("ipv6")
        )
        self.calculator_ipv6_view.navigate_ipv4.connect(
            lambda: self.navigate("ipv4")
        )
        self.vlsm_view.plan_generated.connect(self._on_plan)
        self.planner_view.plan_generated.connect(self._on_plan)
        self.subnetting_view.plan_generated.connect(self._on_plan)
        if self.vlsm_view.plan is not None:
            self._on_plan(self.vlsm_view.plan)

    def _on_plan(self, plan: AddressPlan) -> None:
        """Propage le plan courant aux vues qui le consomment."""
        self.current_plan = plan
        self.dashboard_view.set_plan(plan)
        self.topology_view.set_plan(plan)
        self.reports_view.set_plan(plan)

    # -- navigation ----------------------------------------------------------
    def navigate(self, key: str) -> None:
        """Affiche la page ``key`` et marque son bouton dans la barre latérale."""
        if key not in PAGE_ORDER:
            return
        self.stack.setCurrentIndex(PAGE_ORDER.index(key))
        highlighted = "ipv4" if key == "ipv6" else key
        for nav_key, button in self.nav_buttons.items():
            button.setChecked(nav_key == highlighted)
            _label, icon_name = self._nav_entry(nav_key)
            color = "#FFFFFF" if nav_key == highlighted else "#6FA8DC"
            button.setIcon(icons.qicon(icon_name, color, 22))

    @staticmethod
    def _nav_entry(key: str) -> tuple[str, str]:
        for nav_key, label, icon in NAV_ITEMS:
            if nav_key == key:
                return label, icon
        return key, "share"

    # -- actions de la barre supérieure --------------------------------------
    def _new_project(self) -> None:
        self.navigate("vlsm")
        QMessageBox.information(
            self,
            "Nouveau projet",
            "La gestion des projets (création, ouverture, suppression, "
            "historique) arrive en Phase 4, avec la persistance SQLite "
            "en Phase 5. Préparez dès maintenant vos besoins dans le "
            "VLSM Planner.",
        )

    def _phase5(self) -> None:
        QMessageBox.information(self, "IP Architect", PHASE5_MESSAGE)

    # -- fenêtre ---------------------------------------------------------------
    def resizeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        super().resizeEvent(event)
        card = getattr(self, "_conseil", None)
        if card is not None:
            height = event.size().height()
            card.setMinimumHeight(208 if height >= 950 else 168 if height >= 850 else 118)
            waves = getattr(self, "_conseil_waves", None)
            if waves is not None:
                waves.setVisible(height >= 850)

    def _fit_default_size(self) -> None:
        screen = QApplication.primaryScreen()
        if screen is None:
            self.resize(1400, 880)
            return
        available = screen.availableGeometry()
        width = min(1536, max(1180, available.width() - 40))
        height = min(1024, max(760, available.height() - 40))
        self.resize(width, height)


def run_app(argv: list[str] | None = None) -> int:
    """Lance l'application graphique et retourne le code de sortie."""
    app = QApplication(sys.argv if argv is None else [sys.argv[0], *argv])
    app.setApplicationName("IP Architect")
    app.setOrganizationName("NockiDevTech")
    app.setApplicationVersion(APP_VERSION)
    window = MainWindow()
    window.show()
    return app.exec()
