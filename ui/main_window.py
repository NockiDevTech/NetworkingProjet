"""Fenêtre principale d'IP Architect : navigation latérale + pages.

Aucun calcul réseau ici : la fenêtre branche les vues entre elles et
propage le plan courant (émis par le VLSM Planner et le Subnetting)
vers le Dashboard, la Topologie et les Rapports.
"""

import sys
from pathlib import Path

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QInputDialog,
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

from database.connection import connect
from database.repositories import ProjectRepository
from models.plan import AddressPlan
from models.project import NetworkProject
from services.config_cisco import generate_cisco_config
from services.export_csv import export_plan_csv
from services.export_excel import export_plan_excel
from services.export_pdf import export_plan_pdf
from services.project_compact import EXTENSION, load_compact_project, save_compact_project
from services.project_json import load_project_json, save_project_json
from ui import icons
from ui.dashboard import DashboardView
from ui.calculator_ipv4 import CalculatorIPv4View
from ui.calculator_ipv6 import CalculatorIPv6View
from ui.network_planner_view import NetworkPlannerView
from ui.reports import ReportsView
from ui.settings_view import SettingsView, load_theme
from ui.subnetting_view import SubnettingView
from ui.topology import TopologyView
from ui.routing_view import RoutingView
from ui.topology_designer_view import TopologyDesignerView
from ui.vlsm_view import VLSMView

APP_VERSION = "1.0.0"
STYLESHEET = (
    Path(__file__).resolve().parent.parent / "assets" / "styles" / "app.qss"
)
STYLESHEET_LIGHT = (
    Path(__file__).resolve().parent.parent / "assets" / "styles" / "app_light.qss"
)

# (clé interne, libellé affiché, icône) — ordre de la maquette.
NAV_ITEMS: tuple[tuple[str, str, str], ...] = (
    ("dashboard", "Dashboard", "home"),
    ("ipv4", "Calculateur IPv4", "calculator"),
    ("subnetting", "Subnetting", "layers"),
    ("vlsm", "VLSM Planner", "share"),
    ("planner", "Network Planner", "building"),
    ("topology", "Topologie", "topology"),
    ("designer", "Concepteur", "topology"),
    ("routing", "Routage", "route"),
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
    "designer",
    "routing",
    "reports",
    "settings",
)

SETTINGS = QSettings("NockiDevTech", "IP Architect")


def apply_stylesheet(theme: str = "dark") -> None:
    """Applique la feuille de style (sombre par défaut, claire si demandé)."""
    app = QApplication.instance()
    path = STYLESHEET_LIGHT if theme == "light" else STYLESHEET
    if app is not None and path.is_file():
        app.setStyleSheet(path.read_text(encoding="utf-8"))


class MainWindow(QMainWindow):
    """Fenêtre principale : barre latérale, barre supérieure, pages."""

    def __init__(
        self, parent: QWidget | None = None, db_path: Path | None = None
    ) -> None:
        super().__init__(parent)
        self._db_path = db_path
        self._conn = connect(db_path)
        self._repo = ProjectRepository(self._conn)
        self._current_project: NetworkProject | None = None
        self._theme = load_theme()
        apply_stylesheet(self._theme)
        self.setWindowTitle(f"IP Architect v{APP_VERSION}")
        self.setWindowIcon(icons.asset_qicon("app-icon.png"))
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
        right.addWidget(self._pages(db_path), stretch=1)
        if self._theme == "light":
            self.apply_theme("light")
        main_layout.addLayout(right, stretch=1)

        # Restauration de la session AVANT le branchement des vues : le
        # projet restauré est chargé dans le Network Planner sans écraser
        # le plan par défaut du VLSM Planner ni quitter la page initiale.
        self._init_projects()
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
        logo_name = (
            "logo-light.png"
            if getattr(self, "_theme", "dark") == "light"
            else "app-icon.png"
        )
        logo.setPixmap(icons.asset_pixmap(logo_name, 92))
        self._sidebar_logo = logo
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
        self.project_combo.setMinimumWidth(180)
        self.project_combo.currentIndexChanged.connect(self._project_chosen)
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
        new_button.clicked.connect(self._new_blank_project)
        layout.addWidget(new_button)

        save_button = QPushButton("Enregistrer")
        save_button.setObjectName("TopButton")
        save_button.setIcon(icons.qicon("save", "#3E9BE0", 18))
        save_button.clicked.connect(self.save_current_project)
        layout.addWidget(save_button)

        duplicate_button = QToolButton()
        duplicate_button.setObjectName("TopButton")
        duplicate_button.setIcon(icons.qicon("copy", "#3E9BE0", 18))
        duplicate_button.setToolTip("Dupliquer le projet courant")
        duplicate_button.clicked.connect(self._duplicate_current_project)
        layout.addWidget(duplicate_button)

        delete_button = QToolButton()
        delete_button.setObjectName("TopButton")
        delete_button.setIcon(icons.qicon("trash", "#3E9BE0", 18))
        delete_button.setToolTip("Supprimer le projet courant")
        delete_button.clicked.connect(self._delete_current_project)
        layout.addWidget(delete_button)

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
        self.export_button = export_button
        menu = QMenu(export_button)
        for label_text, handler in (
            ("Rapport PDF (plan)", self._export_pdf),
            ("Tableau Excel (plan)", self._export_excel),
            ("Données CSV (plan)", self._export_csv),
            ("Configuration Cisco IOS (.txt)", self._export_cisco),
            ("Projet JSON (archive)", self._export_project_json),
            ("Projet compact partageable (.ipa)", self._export_compact),
            ("—", None),
            ("Ouvrir un projet (JSON ou .ipa)…", self._import_project_json),
        ):
            action = menu.addAction(label_text)
            if handler is not None:
                action.triggered.connect(handler)
            else:
                action.setEnabled(False)
        export_button.setMenu(menu)
        layout.addWidget(export_button)
        return bar

    # -- pages ---------------------------------------------------------------
    def _pages(self, db_path: Path | None = None) -> QStackedWidget:
        self.dashboard_view = DashboardView()
        self.calculator_ipv4_view = CalculatorIPv4View()
        self.calculator_ipv6_view = CalculatorIPv6View()
        self.subnetting_view = SubnettingView()
        self.vlsm_view = VLSMView()
        self.planner_view = NetworkPlannerView()
        self.topology_view = TopologyView()
        self.designer_view = TopologyDesignerView()
        self.designer_view.set_repository(self._repo)
        self.routing_view = RoutingView()
        self.routing_view.set_repository(self._repo)
        self.routing_view.bind_topology_source(self.designer_view.topology)
        self.reports_view = ReportsView()
        self.reports_view.set_repository(self._repo)
        self.settings_view = SettingsView()
        self.settings_view.theme_callback = self.apply_theme

        views = {
            "dashboard": self.dashboard_view,
            "ipv4": self.calculator_ipv4_view,
            "ipv6": self.calculator_ipv6_view,
            "subnetting": self.subnetting_view,
            "vlsm": self.vlsm_view,
            "planner": self.planner_view,
            "topology": self.topology_view,
            "designer": self.designer_view,
            "routing": self.routing_view,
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
        self.designer_view.set_plan(plan)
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

    # -- projets : persistance SQLite, session, exports ----------------------
    def _init_projects(self) -> None:
        """Remplit le sélecteur et restaure la session (rien de préchargé)."""
        self._current_id: int | None = None
        self._combo_ids: list[int] = []
        self._loading_combo = False
        self._refresh_project_combo()
        last_id = SETTINGS.value("last_project_id")
        restore_id = int(last_id) if last_id else None
        restored = self._repo.get(restore_id) if restore_id else None
        if restored is None:
            summaries = self._repo.list_projects()
            if summaries:
                restore_id = summaries[0].id
                restored = self._repo.get(restore_id)
        if restored is not None:
            self._open_project(restored, restore_id)

    def _refresh_project_combo(self) -> None:
        self._loading_combo = True
        try:
            self.project_combo.clear()
            self._combo_ids = []
            for summary in self._repo.list_projects():
                self.project_combo.addItem(summary.name)
                self._combo_ids.append(summary.id)
            if not self._combo_ids:
                self.project_combo.addItem("Aucun projet")
            elif self._current_id not in self._combo_ids:
                self.project_combo.setCurrentIndex(-1)
            if self._current_id in self._combo_ids:
                self.project_combo.setCurrentIndex(
                    self._combo_ids.index(self._current_id)
                )
        finally:
            self._loading_combo = False

    def _project_chosen(self, index: int) -> None:
        if self._loading_combo or index < 0 or index >= len(self._combo_ids):
            return
        project_id = self._combo_ids[index]
        if project_id == self._current_id:
            return
        project = self._repo.get(project_id)
        if project is not None:
            self._open_project(project, project_id)

    def _new_blank_project(self) -> None:
        """Projet vierge : la page Network Planner repart de zéro."""
        self._current_project = None
        self._current_id = None
        self.planner_view.reset_empty()
        self.designer_view.load_for_project(None)
        self.routing_view.load_for_project(None)
        self._refresh_project_combo()
        self.navigate("planner")

    def _open_project(
        self, project: NetworkProject, project_id: int | None = None
    ) -> None:
        self._current_project = project
        self._current_id = project_id
        self.planner_view.load_project(project)
        self.designer_view.load_for_project(project_id)
        self.routing_view.load_for_project(project_id)
        self.navigate("planner")
        if project_id is not None:
            SETTINGS.setValue("last_project_id", project_id)
            self._repo.record_history("Ouverture", project.name, project_id)
        self._refresh_project_combo()

    def save_current_project(self) -> None:
        """Enregistre le projet édité dans la page Network Planner."""
        project = self.planner_view.project
        if project is None:
            QMessageBox.warning(
                self, "Enregistrement",
                "Aucun projet à enregistrer : générez d'abord un plan "
                "dans le Network Planner.",
            )
            return
        self._current_project = project
        self._current_id = self._repo.save(project, self._current_id)
        self.designer_view.adopt_project(self._current_id)
        self.routing_view.adopt_project(self._current_id)
        SETTINGS.setValue("last_project_id", self._current_id)
        self._repo.record_history("Enregistrement", project.name, self._current_id)
        self._refresh_project_combo()
        QMessageBox.information(
            self, "Enregistrement", f"Projet « {project.name} » enregistré."
        )

    def _duplicate_current_project(self) -> None:
        if self._current_id is None:
            return
        new_id = self._repo.duplicate(self._current_id)
        if new_id is not None:
            project = self._repo.get(new_id)
            if project is not None:
                self._open_project(project, new_id)

    def _delete_current_project(self) -> None:
        if self._current_id is None:
            return
        answer = QMessageBox.question(
            self,
            "Supprimer le projet",
            f"Supprimer définitivement « {self._current_project.name} » ?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._repo.delete(self._current_id)
        self._current_id = None
        self._refresh_project_combo()
        summaries = self._repo.list_projects()
        if summaries:
            project = self._repo.get(summaries[0].id)
            if project is not None:
                self._open_project(project, summaries[0].id)
        else:
            self._current_project = None
            self.planner_view.reset_empty()
            self.designer_view.load_for_project(None)
            self.routing_view.load_for_project(None)
            self._refresh_project_combo()

    def _ensure_plan(self) -> AddressPlan | None:
        if self.current_plan is None or not self.current_plan.subnets:
            QMessageBox.warning(
                self, "Export",
                "Aucun plan à exporter : générez d'abord un plan "
                "(VLSM Planner, Subnetting ou Network Planner).",
            )
            return None
        return self.current_plan

    def _save_dialog(self, default_name: str, filters: str) -> str:
        path, _ = QFileDialog.getSaveFileName(self, "Exporter", default_name, filters)
        return path

    def apply_theme(self, theme: str) -> None:
        """Applique un thème (« dark »/« light ») à toute la fenêtre.

        Feuille de style, logo de la barre latérale (version adaptée) et
        palettes des pages qui dessinent (concepteur, routage, topologie).
        """
        self._theme = theme
        apply_stylesheet(theme)
        logo = getattr(self, "_sidebar_logo", None)
        if logo is not None:
            logo_name = "logo-light.png" if theme == "light" else "app-icon.png"
            logo.setPixmap(icons.asset_pixmap(logo_name, 92))
        for view in (
            getattr(self, "designer_view", None),
            getattr(self, "routing_view", None),
            getattr(self, "topology_view", None),
        ):
            setter = getattr(view, "set_theme", None)
            if callable(setter):
                setter(theme)

    def _export_pdf(self) -> None:
        plan = self._ensure_plan()
        if plan is None:
            return
        path = self._save_dialog("rapport-plan.pdf", "PDF (*.pdf)")
        if path:
            export_plan_pdf(plan, path)
            self._repo.record_history("Export PDF", path, self._current_id)

    def _export_excel(self) -> None:
        plan = self._ensure_plan()
        if plan is None:
            return
        path = self._save_dialog("plan.xlsx", "Excel (*.xlsx)")
        if path:
            export_plan_excel(plan, path)
            self._repo.record_history("Export Excel", path, self._current_id)

    def _export_csv(self) -> None:
        plan = self._ensure_plan()
        if plan is None:
            return
        path = self._save_dialog("plan.csv", "CSV (*.csv)")
        if path:
            export_plan_csv(plan, path)
            self._repo.record_history("Export CSV", path, self._current_id)

    def _export_cisco(self) -> None:
        plan = self._ensure_plan()
        if plan is None:
            return
        project = self.planner_view.project or self._current_project
        vlans: dict[str, int] = {}
        dhcp_names: set[str] = set()
        if project is not None:
            for department in project.departments:
                label = (
                    f"{department.building} — {department.name.strip()}"
                    if department.building
                    else department.name.strip()
                )
                if department.vlan_id is not None:
                    vlans[label] = department.vlan_id
                if department.dhcp:
                    dhcp_names.add(label)
        path = self._save_dialog("configuration-cisco.txt", "Texte (*.txt)")
        if path:
            config = generate_cisco_config(plan, vlans=vlans, dhcp_names=dhcp_names)
            Path(path).write_text(config, encoding="utf-8")
            self._repo.record_history("Export Cisco IOS", path, self._current_id)

    def _export_project_json(self) -> None:
        project = self.planner_view.project or self._current_project
        if project is None:
            QMessageBox.warning(
                self, "Export JSON",
                "Aucun projet à exporter : générez d'abord un plan "
                "dans le Network Planner.",
            )
            return
        path = self._save_dialog("projet.json", "JSON (*.json)")
        if path:
            save_project_json(project, path)
            self._repo.record_history("Export JSON", path, self._current_id)

    def _export_compact(self) -> None:
        """Exporte le projet complet (plan + schéma + routes) en .ipa."""
        project = self.planner_view.project or self._current_project
        if project is None:
            QMessageBox.warning(
                self, "Export compact",
                "Aucun projet à exporter : générez d'abord un plan "
                "dans le Network Planner.",
            )
            return
        path = self._save_dialog(
            "projet.ipa", "Projet compact IP Architect (*.ipa)"
        )
        if path:
            save_compact_project(
                project,
                self.designer_view.topology(),
                self.routing_view.routing_data(),
                path,
            )
            self._repo.record_history("Export compact", path, self._current_id)

    def import_project_file(self, path: str | Path) -> int:
        """Importe un projet (.json ou .ipa compact) ; retourne son id."""
        if str(path).lower().endswith(EXTENSION):
            bundle = load_compact_project(path)
            new_id = self._repo.save(bundle.project)
            if bundle.topology is not None:
                self._repo.save_topology(new_id, bundle.topology.to_dict())
            if bundle.routing is not None:
                self._repo.save_routing(new_id, bundle.routing.to_dict())
            self._open_project(bundle.project, new_id)
            self._repo.record_history("Import compact", str(path), new_id)
            return new_id
        project = load_project_json(path)
        new_id = self._repo.save(project)
        self._open_project(project, new_id)
        self._repo.record_history("Import JSON", str(path), new_id)
        return new_id

    def _import_project_json(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Ouvrir un projet", "",
            "Projets IP Architect (*.json *.ipa);;JSON (*.json);;Compact (*.ipa)",
        )
        if not path:
            return
        try:
            self.import_project_file(path)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Import", f"Lecture impossible : {error}")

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
