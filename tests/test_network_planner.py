"""Tests du Network Planner (Phase 4) : modèles projet et génération globale."""

from ipaddress import IPv4Network

import pytest

from core.network_planner import generate_plan, labelled_departments
from core.validation import CapacityError, ValidationError
from models.department import Department
from models.project import Building, NetworkProject

PARENT = IPv4Network("192.168.10.0/24")


def make_project(departments, method="VLSM", network=PARENT,
                 buildings=("Bâtiment A", "Bâtiment B")):
    return NetworkProject(
        "Réseau Entreprise",
        network,
        tuple(Building(name) for name in buildings),
        tuple(departments),
        method=method,
    )


def example_departments():
    return [
        Department("Commercial", 100, vlan_id=10, dhcp=True, building="Bâtiment A"),
        Department("Administration", 50, vlan_id=20, building="Bâtiment A"),
        Department("Informatique", 25, vlan_id=30, building="Bâtiment B"),
        Department("Serveurs", 10, vlan_id=40, dhcp=True, building="Bâtiment B"),
    ]


def test_plan_vlsm_deux_batiments():
    plan = generate_plan(make_project(example_departments()))
    assert plan.method == "VLSM"
    assert [s.subnet.name for s in plan.subnets] == [
        "Bâtiment A — Commercial",
        "Bâtiment A — Administration",
        "Bâtiment B — Informatique",
        "Bâtiment B — Serveurs",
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
    assert plan.utilization == pytest.approx(93.75)


def test_meme_nom_dans_deux_batiments():
    plan = generate_plan(make_project([
        Department("RH", 20, building="Bâtiment A"),
        Department("RH", 30, building="Bâtiment B"),
    ]))
    assert sorted(s.subnet.name for s in plan.subnets) == [
        "Bâtiment A — RH",
        "Bâtiment B — RH",
    ]


def test_meme_nom_meme_batiment_rejete():
    with pytest.raises(ValidationError, match="en double"):
        generate_plan(make_project([
            Department("RH", 20, building="Bâtiment A"),
            Department("RH", 10, building="Bâtiment A"),
        ]))


def test_batiment_inconnu_rejete():
    with pytest.raises(ValidationError, match="inconnu"):
        generate_plan(make_project([Department("RH", 20, building="Bâtiment Z")]))


def test_departement_sans_batiment_rejete():
    with pytest.raises(ValidationError, match="aucun bâtiment"):
        generate_plan(make_project([Department("RH", 20)]))


def test_vlan_en_double_entre_batiments_rejete():
    with pytest.raises(ValidationError, match="VLAN en double"):
        generate_plan(make_project([
            Department("A", 10, vlan_id=10, building="Bâtiment A"),
            Department("B", 10, vlan_id=10, building="Bâtiment B"),
        ]))


def test_capacite_insuffisante():
    with pytest.raises(CapacityError):
        generate_plan(make_project([
            Department("Énorme", 1000, building="Bâtiment A"),
        ]))


def test_mode_flsm_blocs_identiques():
    plan = generate_plan(make_project(
        example_departments(), method="FLSM", network=IPv4Network("192.168.10.0/23")
    ))
    assert plan.method == "FLSM"
    assert {s.subnet.network.prefixlen for s in plan.subnets} == {25}
    assert [s.subnet.name for s in plan.subnets] == [
        "Bâtiment A — Commercial",
        "Bâtiment A — Administration",
        "Bâtiment B — Informatique",
        "Bâtiment B — Serveurs",
    ]


def test_batiment_casse_insensible():
    labelled = labelled_departments(make_project([
        Department("RH", 5, building="bâtiment a"),
    ]))
    assert labelled[0].name == "Bâtiment A — RH"
    assert labelled[0].building == "Bâtiment A"


def test_noms_nettoyes():
    assert Building("  Siège  ").name == "Siège"
    assert Department("RH", 5, building="  Siège ").building == "Siège"
    assert make_project(example_departments()).name == "Réseau Entreprise"


@pytest.mark.parametrize(
    "build",
    [
        lambda: Building("   "),
        lambda: Department("RH", 5, building="  "),
        lambda: make_project(example_departments(), method="XYZ"),
        lambda: NetworkProject(
            "  ", PARENT, (Building("A"),),
            (Department("RH", 5, building="A"),),
        ),
        lambda: NetworkProject(
            "E", PARENT, (Building("A"), Building("a")),
            (Department("RH", 5, building="A"),),
        ),
        lambda: NetworkProject("E", PARENT, (), (Department("RH", 5),)),
        lambda: NetworkProject("E", PARENT, (Building("A"),), ()),
    ],
)
def test_modeles_invalides(build):
    with pytest.raises(ValueError):
        build()
