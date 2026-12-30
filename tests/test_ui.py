"""Tests d'interface (Phase 3) en mode offscreen, sans pytest-qt.

Le module est ignoré si PySide6 (ou ses bibliothèques système) est absent.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

try:
    from PySide6.QtWidgets import QApplication  # noqa: E402
except (ImportError, RuntimeError) as exc:  # bibliothèques système Qt absentes
    pytest.skip(f"PySide6 inutilisable dans cet environnement : {exc}", allow_module_level=True)

from models.plan import GatewayStrategy  # noqa: E402
from models.project import example_project  # noqa: E402
from ui.main_window import NAV_ITEMS, PAGE_ORDER, MainWindow  # noqa: E402
from ui.settings_view import load_defaults, save_defaults  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture()
def window(qapp):
    win = MainWindow()
    win.resize(1536, 1024)
    win.show()
    qapp.processEvents()
    yield win
    win.close()
    win.deleteLater()
    qapp.processEvents()


def _table_text(table, row, column):
    item = table.item(row, column)
    return item.text() if item is not None else ""


EXAMPLE_NEEDS = [
    ("Commercial", 100),
    ("Administration", 50),
    ("Informatique", 25),
    ("Serveurs", 10),
]


def _fill_vlsm(window, network="192.168.10.0/24"):
    """Saisit les besoins de référence dans le VLSM Planner et génère."""
    view = window.vlsm_view
    view.network_combo.setCurrentText(network)
    view._set_needs(list(EXAMPLE_NEEDS))
    view.generate_button.click()


def test_barre_laterale_conforme_a_la_maquette(window):
    labels = [text for _key, text, _icon in NAV_ITEMS]
    assert labels == [
        "Dashboard",
        "Calculateur IPv4",
        "Subnetting",
        "VLSM Planner",
        "Network Planner",
        "Topologie",
        "Concepteur",
        "Routage",
        "Rapports",
        "Paramètres",
    ]
    assert set(window.nav_buttons) == {key for key, _t, _i in NAV_ITEMS}
    assert window.windowTitle() == "IP Architect v1.0.0"


def test_page_initiale_vlsm_vide(window):
    assert PAGE_ORDER[window.stack.currentIndex()] == "vlsm"
    assert window.nav_buttons["vlsm"].isChecked()

    # Démarrage à vide : aucun plan pré-généré, une seule ligne blanche.
    assert window.current_plan is None
    view = window.vlsm_view
    assert view.plan is None
    assert view.network_combo.currentText() == ""
    assert view.needs_table.rowCount() == 1
    assert _table_text(view.needs_table, 0, 0) == ""
    assert _table_text(view.needs_table, 0, 1) == ""
    assert view.percent_label.text() == "—"
    assert view.status_card.title_label.text() == "Aucun plan"


def test_vlsm_plan_apres_saisie(window):
    _fill_vlsm(window)
    plan = window.current_plan
    assert plan is not None
    assert plan.method == "VLSM"
    assert str(plan.parent) == "192.168.10.0/24"
    assert [s.subnet.name for s in plan.subnets] == [
        "Commercial",
        "Administration",
        "Informatique",
        "Serveurs",
    ]
    assert [str(s.subnet.network) for s in plan.subnets] == [
        "192.168.10.0/25",
        "192.168.10.128/26",
        "192.168.10.192/27",
        "192.168.10.224/28",
    ]
    assert [str(s.subnet.gateway) for s in plan.subnets] == [
        "192.168.10.1",
        "192.168.10.129",
        "192.168.10.193",
        "192.168.10.225",
    ]

    view = window.vlsm_view
    assert view.percent_label.text() == "93,8 %"
    assert view.subnets_stat.value_label.text() == "4"
    assert view.hosts_stat.value_label.text() == "185"
    assert view.status_card.title_label.text() == "Aucun chevauchement"
    assert _table_text(view.needs_table, 0, 0) == "Commercial"
    assert _table_text(view.needs_table, 0, 5) == "192.168.10.1 – 192.168.10.126"
    assert _table_text(view.needs_table, 3, 3) == "192.168.10.224/28"
    assert view.summary_labels[0].text() == "Réseau principal : 192.168.10.0/24"


def test_navigation_par_la_barre_laterale(window, qapp):
    for key, _label, _icon in NAV_ITEMS:
        window.nav_buttons[key].click()
        qapp.processEvents()
        assert PAGE_ORDER[window.stack.currentIndex()] == key
        assert window.nav_buttons[key].isChecked()


def test_navigation_depuis_le_dashboard_vers_ipv6(window, qapp):
    window.navigate("dashboard")
    window.dashboard_view.navigate.emit("ipv6")
    qapp.processEvents()
    assert PAGE_ORDER[window.stack.currentIndex()] == "ipv6"
    # Pas d'entrée « IPv6 » dans la maquette : le bouton IPv4 reste marqué.
    assert window.nav_buttons["ipv4"].isChecked()


def test_calculateur_ipv4(window, qapp):
    window.navigate("ipv4")
    qapp.processEvents()
    view = window.calculator_ipv4_view
    view.input_edit.setText("10.0.0.5/30")
    view.analyze_button.click()
    assert not view.error.isVisible()
    assert _table_text(view.result_table, 1, 1) == "10.0.0.4"
    assert _table_text(view.result_table, 7, 1) == "2"

    view.input_edit.setText("999.1.1.1")
    view.analyze_button.click()
    assert view.error.isVisible()
    assert "invalide" in view.error.text()


def test_calculateur_ipv6(window, qapp):
    window.navigate("ipv6")
    qapp.processEvents()
    view = window.calculator_ipv6_view
    view.input_edit.setText("2001:db8::1/64")
    view.analyze_button.click()
    assert not view.error.isVisible()
    assert _table_text(view.result_table, 0, 1) == "2001:db8::1"
    assert _table_text(view.result_table, 3, 1) == "/64"

    view.input_edit.setText("pas-une-ipv6")
    view.analyze_button.click()
    assert view.error.isVisible()


def test_page_subnetting_flsm(window):
    view = window.subnetting_view
    view.network_edit.setText("192.168.10.0/24")
    view.generate_button.click()
    assert view.result_table.rowCount() == 4
    assert "100,0 %" in view.stats_label.text()

    view.value_spin.setValue(2)
    view.generate_button.click()
    assert view.result_table.rowCount() == 2
    assert _table_text(view.result_table, 1, 1) == "192.168.10.128/25"


def test_vlsm_depasse_la_capacite(window):
    view = window.vlsm_view
    view.network_combo.setCurrentText("192.168.10.0/24")
    view._set_needs([("Trop gros", 1000)])
    view.generate_button.click()
    assert view.error.isVisible()
    assert "Capacité insuffisante" in view.error.text()
    assert view.percent_label.text() == "—"
    assert view.status_card.title_label.text() == "Plan invalide"


def test_vlsm_ajout_et_retrait_de_ligne(window):
    view = window.vlsm_view
    assert view.needs_table.rowCount() == 1
    view.add_button.click()
    assert view.needs_table.rowCount() == 2
    view.remove_button.click()
    assert view.needs_table.rowCount() == 1


def test_vlsm_methode_flsm(window):
    view = window.vlsm_view
    view._set_needs(list(EXAMPLE_NEEDS))
    view.network_combo.setCurrentText("192.168.10.0/23")
    view.method_combo.setCurrentText("FLSM")
    view.generate_button.click()
    assert not view.error.isVisible()
    assert window.current_plan is not None
    assert window.current_plan.method == "FLSM"
    prefixlens = {
        s.subnet.network.prefixlen for s in window.current_plan.subnets
    }
    assert prefixlens == {25}
    assert [s.subnet.name for s in window.current_plan.subnets] == [
        "Commercial",
        "Administration",
        "Informatique",
        "Serveurs",
    ]


def test_plan_propage_a_topologie_et_rapports(window):
    _fill_vlsm(window)
    assert window.topology_view.table.rowCount() == 4
    assert window.reports_view.table.rowCount() == 4
    assert "93,8 %" in window.reports_view.summary_label.text()
    assert "192.168.10.0/24" in window.dashboard_view.project_label.text()


def test_panneau_explication_ipv4(window, qapp):
    window.navigate("ipv4")
    qapp.processEvents()
    view = window.calculator_ipv4_view
    panel = view.explanation_panel
    assert panel.isHidden()  # rien à expliquer tant qu'aucun calcul

    view.input_edit.setText("192.168.1.10/24")
    view.analyze_button.click()
    qapp.processEvents()
    assert not panel.isHidden()
    assert not panel.text_edit.isVisible()  # replié par défaut
    panel.toggle_button.click()
    qapp.processEvents()
    assert panel.text_edit.isVisible()
    assert "11111111.11111111" in panel.text_edit.toPlainText()


def test_panneau_explication_vlsm(window, qapp):
    _fill_vlsm(window)
    qapp.processEvents()
    panel = window.vlsm_view.explanation_panel
    assert not panel.isHidden()
    assert "Ordre de traitement" in panel.text_edit.toPlainText()
    panel.toggle_button.click()
    qapp.processEvents()
    assert panel.text_edit.isVisible()
    assert "100 équipements + 1 passerelle" in panel.text_edit.toPlainText()


def test_parametres_enregistres(window, qapp):
    window.navigate("settings")
    qapp.processEvents()
    before = load_defaults()
    try:
        view = window.settings_view
        view.strategy_combo.setCurrentIndex(
            list(GatewayStrategy).index(GatewayStrategy.LAST)
        )
        view.count_checkbox.setChecked(False)
        view.save_button.click()
        assert load_defaults() == (GatewayStrategy.LAST, False)
        assert view.saved_label.isVisible()
    finally:
        save_defaults(*before)


def test_editeur_cellule_lisible(window, qapp):
    """Pendant l'édition d'une cellule, le texte doit rester entièrement visible.

    Régression : le padding vertical du QSS global des QLineEdit tronquait
    le texte dans l'éditeur de cellule (nom du service et équipements
    illisibles pendant la saisie, corrects après validation).
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QLineEdit

    from ui.components.delegates import EditableCellDelegate

    view = window.vlsm_view
    view._set_needs(list(EXAMPLE_NEEDS))
    table = view.needs_table
    assert isinstance(table.itemDelegate(), EditableCellDelegate)

    for column, expected_old, new_text in (
        (0, "Commercial", "Direction"),
        (1, "100", "120"),
    ):
        table.editItem(table.item(0, column))
        qapp.processEvents()
        editor = qapp.focusWidget()
        assert isinstance(editor, QLineEdit)
        assert editor.text() == expected_old
        # L'éditeur occupe (presque) toute la hauteur de la ligne...
        assert editor.height() >= table.rowHeight(0) - 4
        # ...avec un texte blanc sur fond bleu nuit et un padding minimal.
        palette = editor.palette()
        assert palette.color(QPalette.ColorRole.Text) == QColor("#FFFFFF")
        assert palette.color(QPalette.ColorRole.Base) == QColor("#0B1D37")
        assert "padding: 1px 8px" in editor.styleSheet()
        # La frappe puis Entrée valident la cellule.
        QTest.keyClicks(editor, new_text)
        QTest.keyClick(editor, Qt.Key.Key_Return)
        qapp.processEvents()
        assert table.item(0, column).text() == new_text


def test_network_planner_plan_apres_chargement(window, qapp):
    from PySide6.QtCore import Qt

    view = window.planner_view
    view.load_project(example_project())
    assert view.results_table.rowCount() == 4
    assert view._building_names() == ["Bâtiment A", "Bâtiment B"]
    assert view.departments_table.rowCount() == 4
    dhcp_item = view.departments_table.item(0, 4)
    assert dhcp_item.checkState() == Qt.CheckState.Checked

    view.generate_button.click()
    qapp.processEvents()
    plan = window.current_plan
    assert plan is not None and plan.method == "VLSM"
    assert [s.subnet.name for s in plan.subnets] == [
        "Bâtiment A — Commercial",
        "Bâtiment A — Administration",
        "Bâtiment B — Informatique",
        "Bâtiment B — Serveurs",
    ]
    assert _table_text(view.results_table, 0, 0) == "Bâtiment A — Commercial"
    assert _table_text(view.results_table, 3, 3) == "192.168.10.224/28"
    assert "185 équipements" in view.results_stats.text()
    assert window.topology_view.table.rowCount() == 4


def test_network_planner_ajout_batiment(window):
    view = window.planner_view
    view.load_project(example_project())
    assert view.add_building("Bâtiment C")
    assert not view.add_building("bâtiment c")
    assert not view.add_building("   ")
    assert view._building_names() == ["Bâtiment A", "Bâtiment B", "Bâtiment C"]
    combo = view.departments_table.cellWidget(0, 0)
    assert combo.itemText(combo.count() - 1) == "Bâtiment C"


def test_network_planner_flsm(window):
    view = window.planner_view
    view.load_project(example_project())
    view.network_combo.setCurrentText("192.168.10.0/23")
    view.method_combo.setCurrentText("FLSM")
    view.generate_button.click()
    assert not view.error.isVisible()
    assert window.current_plan.method == "FLSM"
    assert {s.subnet.network.prefixlen for s in window.current_plan.subnets} == {25}


def test_network_planner_erreur_equipements(window, qapp):
    window.navigate("planner")
    qapp.processEvents()
    view = window.planner_view
    view.load_project(example_project())
    view.departments_table.item(0, 2).setText("abc")
    view.generate_button.click()
    qapp.processEvents()
    assert view.error.isVisible()
    assert "invalide pour « Commercial »" in view.error.text()
    assert view.results_table.rowCount() == 0


def test_network_planner_ajout_retrait_departement(window):
    view = window.planner_view
    view.load_project(example_project())
    view.add_department_button.click()
    assert view.departments_table.rowCount() == 5
    view.remove_department_button.click()
    assert view.departments_table.rowCount() == 4


# -- Concepteur de topologie ------------------------------------------------------


def _fresh_designer(window):
    """Page Concepteur neuve : topologie autonome vidée puis rechargée."""
    from models.topology import Topology

    window._repo.save_topology(None, Topology().to_dict())
    window.navigate("designer")
    page = window.designer_view
    page.load_for_project(None)
    return page


def test_designer_add_connect_properties(window):
    from models.topology import DeviceKind

    page = _fresh_designer(window)
    assert page.topology().devices == []
    router = page.add_device(DeviceKind.ROUTER)
    switch = page.add_device(DeviceKind.SWITCH)
    assert len(page.topology().devices) == 2
    assert page.topology().device(router).name == "Routeur"
    assert page.topology().device(switch).name == "Switch"

    page.connect_devices(router, switch)
    assert len(page.topology().links()) == 1

    # VLAN + IP via le panneau de propriétés du routeur
    page.select_device(router)
    table = page._ifaces_table
    assert table.rowCount() == 2
    table.cellWidget(0, 1).setValue(10)
    ip_edit = table.cellWidget(0, 2)
    ip_edit.setText("192.168.10.1/25")
    ip_edit.editingFinished.emit()
    iface = page.topology().device(router).interfaces[0]
    assert iface.vlan_id == 10
    assert iface.ip == "192.168.10.1/25"
    assert "192.168.10.0/25" in page._ip_hint.text()

    # Persistance autonome
    saved = window._repo.load_topology(None)
    assert {d["name"] for d in saved["devices"]} == {"Routeur", "Switch"}

    # IP invalide : rejetée, l'ancienne valeur est conservée
    page.select_device(router)
    ip_edit = page._ifaces_table.cellWidget(0, 2)
    ip_edit.setText("nimp")
    ip_edit.editingFinished.emit()
    assert page.topology().device(router).interfaces[0].ip == "192.168.10.1/25"


def test_designer_plan_hint(window):
    from ipaddress import IPv4Network

    from core.vlsm import plan_vlsm
    from models.department import Department
    from models.topology import DeviceKind

    page = _fresh_designer(window)
    client = page.add_device(DeviceKind.CLIENT)
    page.select_device(client)
    ip_edit = page._ifaces_table.cellWidget(0, 2)
    ip_edit.setText("192.168.10.5/25")
    ip_edit.editingFinished.emit()
    assert "192.168.10.0/25" in page._ip_hint.text()

    plan = plan_vlsm(IPv4Network("192.168.10.0/24"), [Department("Compta", 50)])
    page.set_plan(plan)
    assert "Compta" in page._ip_hint.text()


def test_designer_link_mode_and_delete(window):
    from models.topology import DeviceKind

    page = _fresh_designer(window)
    a = page.add_device(DeviceKind.ROUTER)
    b = page.add_device(DeviceKind.CLIENT)
    page.connect_devices(a, b)
    assert len(page.topology().links()) == 1

    page.select_device(b)
    page.delete_selected()
    assert len(page.topology().devices) == 1
    assert page.topology().links() == []

    # Mode liaison : deux clics relient deux équipements
    c = page.add_device(DeviceKind.SERVER)
    page._link_button.setChecked(True)
    page._on_link_click(page._items[a])
    page._on_link_click(page._items[c])
    assert len(page.topology().links()) == 1
    page._link_button.setChecked(False)


# -- Planificateur de routage ---------------------------------------------------------


def _fresh_routing(window):
    """Page Routage neuve : topologie et routes autonomes vidées."""
    from models.routing import RoutingData
    from models.topology import Topology

    page_designer = _fresh_designer(window)
    window._repo.save_routing(None, RoutingData().to_dict())
    view = window.routing_view
    view.load_for_project(None)
    return view, page_designer


def _router_with_ips(designer, specs):
    """Crée un routeur dans le concepteur et lui donne des IP d'interface."""
    from models.topology import DeviceKind

    router_id = designer.add_device(DeviceKind.ROUTER)
    device = designer.topology().device(router_id)
    for iface, ip in specs:
        device.interface(iface).ip = ip
    return router_id


def test_routing_connected_and_static_flow(window):
    from models.topology import DeviceKind

    view, designer = _fresh_routing(window)
    r1 = _router_with_ips(
        designer,
        [("GigabitEthernet0/0", "192.168.10.1/24"),
         ("GigabitEthernet0/1", "192.168.20.1/24")],
    )
    r2 = _router_with_ips(
        designer,
        [("GigabitEthernet0/0", "192.168.20.2/24"),
         ("GigabitEthernet0/1", "192.168.30.1/24")],
    )
    designer.connect_devices(r1, r2)

    window.navigate("routing")
    assert view.router_combo.count() == 2
    assert view.selected_router_id() == r1

    # Routes connectées automatiques, joignabilité initiale
    assert view._routes_table.rowCount() == 2
    reach = {
        view._reach_table.item(r, 0).text(): view._reach_table.cellWidget(r, 1).text()
        for r in range(view._reach_table.rowCount())
    }
    assert reach["192.168.10.0/24"] == "Connectée"
    assert reach["192.168.30.0/24"] == "Non joignable"

    # Ajout d'une route statique via le formulaire
    view.destination_edit.setText("192.168.30.0/24")
    view.next_hop_edit.setText("192.168.20.2")
    assert view.add_static_route()
    assert view._routes_table.rowCount() == 3
    reach = {
        view._reach_table.item(r, 0).text(): view._reach_table.cellWidget(r, 1).text()
        for r in range(view._reach_table.rowCount())
    }
    assert reach["192.168.30.0/24"] == "Statique via 192.168.20.2"

    # Persistance autonome
    saved = window._repo.load_routing(None)
    assert saved["routes"][0]["destination"] == "192.168.30.0/24"

    # Destination invalide : erreur affichée, rien n'est ajouté
    view.destination_edit.setText("nimp")
    view.next_hop_edit.setText("192.168.20.2")
    assert not view.add_static_route()
    assert view._routes_table.rowCount() == 3
    assert not view._form_error.isHidden()

    # Suppression de la route statique (ligne 2)
    view._routes_table.selectRow(2)
    view.delete_selected()
    assert view._routes_table.rowCount() == 2
    assert window._repo.load_routing(None)["routes"] == []

    # Une route connectée ne se supprime pas ici
    view._routes_table.selectRow(0)
    view.delete_selected()
    assert view._routes_table.rowCount() == 2


def test_routing_default_route_and_empty_state(window):
    view, designer = _fresh_routing(window)
    # Aucun routeur : état vide guidé
    window.navigate("routing")
    assert view.router_combo.count() == 0
    assert not view._empty_label.isHidden()

    _router_with_ips(designer, [("GigabitEthernet0/0", "192.168.10.1/24")])
    view.refresh()
    assert view.router_combo.count() == 1
    assert view._empty_label.isHidden()

    view.next_hop_edit.setText("192.168.10.254")
    assert view.add_default_route()
    kinds = [
        view._routes_table.item(r, 0).text()
        for r in range(view._routes_table.rowCount())
    ]
    assert kinds == ["Connectée", "Par défaut"]
    assert not view.add_default_route()  # doublon de route par défaut refusé


# -- Thème clair/sombre -------------------------------------------------------------


def test_theme_toggle_and_persistence(window, qapp):
    from ui.main_window import apply_stylesheet
    from ui.settings_view import load_theme, save_theme

    save_theme("dark")
    assert load_theme() == "dark"

    window.apply_theme("light")
    sheet = qapp.styleSheet()
    assert "#f2f5f9" in sheet  # fond clair chargé
    # La palette du concepteur suit le thème
    from PySide6.QtGui import QColor

    assert window.designer_view._pal["scene_bg"] == "#EAF1F8"
    assert QColor(window.designer_view._scene.backgroundBrush().color()) == QColor("#EAF1F8")
    # Le logo clair est en place dans la barre latérale
    assert not window._sidebar_logo.pixmap().isNull()

    window.apply_theme("dark")
    assert "#0A1527" in qapp.styleSheet()
    assert window.designer_view._pal["scene_bg"] == "#0B1D37"

    # Sauvegarde via la page Paramètres puis rechargement
    save_theme("light")
    assert load_theme() == "light"
    save_theme("dark")
    apply_stylesheet(load_theme())


# -- Format compact partageable (.ipa) -----------------------------------------------


def test_compact_import_end_to_end(window, tmp_path):
    from models.project import example_project
    from models.routing import RoutingData
    from models.topology import DeviceKind, Topology
    from services.project_compact import save_compact_project

    _fresh_routing(window)
    topo = Topology()
    router = topo.add_device(DeviceKind.ROUTER)
    server = topo.add_device(DeviceKind.SERVER)
    topo.connect(router.id, "GigabitEthernet0/0", server.id, "Ethernet0")
    topo.device(router.id).interfaces[0].ip = "192.168.10.1/24"
    routing = RoutingData()
    routing.add_route(router.id, "192.168.30.0/24", "192.168.10.2")

    path = tmp_path / "projet-ami.ipa"
    save_compact_project(example_project(), topo, routing, path)

    new_id = window.import_project_file(path)
    assert new_id
    assert window._current_project.name == example_project().name
    # Le schéma et les routes importés sont chargés dans les pages
    assert len(window.designer_view.topology().devices) == 2
    iface = window.designer_view.topology().device(router.id).interfaces[0]
    assert iface.ip == "192.168.10.1/24"
    routes = window.routing_view.routing_data().routes
    assert [r.destination for r in routes] == ["192.168.30.0/24"]
