"""Tests de la Phase 5 : persistance SQLite, exports, configuration Cisco.

La partie interface suit le même patron que ``test_ui.py`` (mode offscreen,
module ignoré si PySide6 est absent).
"""

import csv
import os
from dataclasses import replace
from ipaddress import IPv4Address, IPv4Network

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core.advice import plan_advice
from core.ipv4 import calculate
from core.network_planner import generate_plan
from core.subnetting import dhcp_pool, explain_planned_subnet
from database.connection import connect
from database.repositories import ProjectRepository
from models.project import example_project
from services.config_cisco import generate_cisco_config
from services.export_csv import export_plan_csv
from services.export_excel import export_plan_excel
from services.export_pdf import export_plan_pdf
from services.project_json import load_project_json, save_project_json

try:
    from PySide6.QtWidgets import QApplication, QMessageBox

    from ui.main_window import MainWindow
except (ImportError, RuntimeError):  # bibliothèques système Qt absentes
    QApplication = None


@pytest.fixture()
def repo(tmp_path):
    conn = connect(tmp_path / "test.db")
    yield ProjectRepository(conn)
    conn.close()


@pytest.fixture()
def plan():
    return generate_plan(example_project())


# -- persistance SQLite -------------------------------------------------------


def test_save_get_roundtrip(repo):
    project = example_project()
    project_id = repo.save(project)
    assert repo.get(project_id) == project


def test_save_update_keeps_id(repo):
    project_id = repo.save(example_project())
    modified = replace(example_project(), name="Réseau renommé")
    assert repo.save(modified, project_id) == project_id
    assert repo.get(project_id).name == "Réseau renommé"
    assert repo.count() == 1


def test_delete_cascades(repo):
    project_id = repo.save(example_project())
    assert repo.delete(project_id) is True
    assert repo.get(project_id) is None
    assert repo.delete(project_id) is False


def test_duplicate(repo):
    project_id = repo.save(example_project())
    copy_id = repo.duplicate(project_id)
    assert copy_id != project_id
    assert repo.get(copy_id).name == "Réseau Entreprise (copie)"
    assert repo.get(copy_id).departments == example_project().departments


def test_fresh_repository_is_empty(repo):
    # Démarrage à vide : aucune donnée fictive préchargée.
    assert repo.count() == 0
    assert repo.list_projects() == []


def test_history_order_and_filter(repo):
    project_id = repo.save(example_project())
    repo.record_history("Ouverture", "Réseau Entreprise", project_id)
    repo.record_history("Enregistrement", "Réseau Entreprise", project_id)
    actions = [entry.action for entry in repo.history(project_id)]
    assert actions == ["Enregistrement", "Ouverture"]
    assert repo.history(project_id=999) == []


def test_list_projects_recent_first(repo):
    repo.save(example_project())
    repo.save(replace(example_project(), name="Second"))
    names = [summary.name for summary in repo.list_projects()]
    assert names[0] == "Second"


# -- JSON projet ---------------------------------------------------------------


def test_project_json_roundtrip(tmp_path, repo):
    project = example_project()
    path = tmp_path / "projet.json"
    save_project_json(project, path)
    assert load_project_json(path) == project


def test_project_json_rejects_unknown_format(tmp_path):
    path = tmp_path / "autre.json"
    path.write_text('{"format": "autre-chose"}', encoding="utf-8")
    with pytest.raises(ValueError):
        load_project_json(path)


# -- exports -------------------------------------------------------------------


def test_export_csv(tmp_path, plan):
    path = tmp_path / "plan.csv"
    export_plan_csv(plan, path)
    with open(path, encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.reader(handle, delimiter=";"))
    assert rows[0][0] == "Service"
    assert len(rows) == 1 + len(plan.subnets)
    assert rows[1][0] == "Bâtiment A — Commercial"


def test_export_excel(tmp_path, plan):
    from openpyxl import load_workbook

    path = tmp_path / "plan.xlsx"
    export_plan_excel(plan, path)
    workbook = load_workbook(path)
    assert workbook.sheetnames == ["Plan d'adressage", "Statistiques"]
    sheet = workbook["Plan d'adressage"]
    assert sheet.max_row == 1 + len(plan.subnets)


def test_export_pdf(tmp_path, plan):
    path = tmp_path / "plan.pdf"
    export_plan_pdf(plan, path)
    data = path.read_bytes()
    assert data.startswith(b"%PDF")
    assert len(data) > 1000


# -- configuration Cisco --------------------------------------------------------


def test_cisco_config(plan):
    config = generate_cisco_config(
        plan,
        vlans={"Bâtiment A — Commercial": 10},
        dhcp_names={"Bâtiment A — Commercial"},
    )
    assert "interface GigabitEthernet0/0.1" in config
    assert "encapsulation dot1Q 10" in config
    assert "ip address 192.168.10.1 255.255.255.128" in config
    assert "ip dhcp pool BATIMENT_A_COMMERCIAL" in config
    assert "interface GigabitEthernet0/0.4" in config
    # Seul le premier département demande DHCP : un seul pool.
    assert config.count("ip dhcp pool") == 1
    assert config.rstrip().endswith("write memory")


# -- utilitaires de plan ---------------------------------------------------------


def test_dhcp_pool_excludes_gateway():
    details = calculate(IPv4Address("192.168.10.0"), 25)
    pool = dhcp_pool(details, IPv4Address("192.168.10.1"))
    assert pool == (IPv4Address("192.168.10.2"), IPv4Address("192.168.10.126"))


def test_dhcp_pool_empty_when_gateway_takes_all():
    details = calculate(IPv4Address("192.168.10.0"), 30)
    one_left = replace(
        details, first_usable=details.first_usable, last_usable=details.first_usable
    )
    assert dhcp_pool(one_left, details.first_usable) is None


def test_explain_planned_subnet(plan):
    text = explain_planned_subnet(plan.subnets[0])
    assert "100 équipements" in text
    assert "/25" in text


def test_advice_flags_oversized_and_low_utilization():
    from models.department import Department
    from models.project import Building, NetworkProject

    # En FLSM, tous les blocs ont la même taille : le petit département
    # hérite d'un bloc surdimensionné pour ses 2 équipements.
    project = NetworkProject(
        name="Test",
        network=IPv4Network("10.0.0.0/24"),
        buildings=(Building("B"),),
        departments=(
            Department("Grand", 100, building="B"),
            Department("Minuscule", 2, building="B"),
        ),
        method="FLSM",
    )
    advice = plan_advice(generate_plan(project))
    assert any("surdimensionné" in item for item in advice)


def test_advice_empty_for_example(plan):
    assert plan_advice(plan) == []


# -- interface -------------------------------------------------------------------

if QApplication is not None:

    @pytest.fixture(scope="session")
    def qapp():
        app = QApplication.instance() or QApplication([])
        yield app

    @pytest.fixture()
    def main_window(qapp, tmp_path, monkeypatch):
        monkeypatch.setattr(
            QMessageBox,
            "information",
            staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok),
        )
        monkeypatch.setattr(
            QMessageBox,
            "warning",
            staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok),
        )
        monkeypatch.setattr(
            QMessageBox,
            "question",
            staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes),
        )
        window = MainWindow(db_path=tmp_path / "ui.db")
        window.resize(1536, 1024)
        window.show()
        qapp.processEvents()
        yield window
        window.close()
        window.deleteLater()
        qapp.processEvents()

    def test_main_window_starts_empty(main_window):
        assert main_window.project_combo.itemText(0) == "Aucun projet"
        assert main_window.planner_view.plan is None
        assert main_window.current_plan is None

    def test_load_project_generates_plan(main_window):
        main_window.planner_view.load_project(example_project())
        assert main_window.planner_view.plan is not None
        assert len(main_window.planner_view.plan.subnets) == 4
        assert main_window.planner_view.results_table.columnCount() == 6

    def test_save_records_history(main_window):
        main_window.planner_view.load_project(example_project())
        main_window.save_current_project()
        actions = [entry.action for entry in main_window._repo.history()]
        assert "Enregistrement" in actions

    def test_address_map_hover_no_error(main_window):
        # Régression Windows : globalPosition() est un QPointF (Qt6) alors
        # que QToolTip.showText exige un QPoint — le survol ne doit rien lever.
        from PySide6.QtCore import QEvent, QPointF, Qt
        from PySide6.QtGui import QMouseEvent

        main_window.planner_view.load_project(example_project())
        widget = main_window.planner_view.address_map
        widget.resize(800, 60)
        event = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(10, 10),
            QPointF(10, 10),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        )
        widget.mouseMoveEvent(event)  # ne doit pas lever TypeError

    def test_reports_history_visible(main_window):
        main_window.planner_view.load_project(example_project())
        main_window.save_current_project()
        main_window.reports_view.refresh_history()
        assert main_window.reports_view.history_list.count() >= 1
