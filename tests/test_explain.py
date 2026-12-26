"""Tests du moteur d'explication pas à pas (mode apprentissage)."""

from ipaddress import IPv4Network

from core.explain import explain_flsm, explain_ipv4, explain_ipv6, explain_plan
from core.flsm import flsm_by_count, flsm_by_hosts
from core.ipv4 import analyze as analyze_ipv4
from core.ipv6 import analyze as analyze_ipv6
from core.network_planner import generate_plan
from models.department import Department
from models.plan import GatewayStrategy
from models.project import Building, NetworkProject, example_project


def test_explain_ipv4_complet():
    text = explain_ipv4(analyze_ipv4("192.168.1.10/24"))
    assert "24 bits pour le réseau, 32 − 24 = 8 bits" in text
    assert "2^8 = 256 adresses au total" in text
    assert "11111111.11111111.11111111.00000000 = 255.255.255.0" in text
    assert "11000000.10101000.00000001.00001010" in text  # IP en binaire
    assert "192 ET 255 = 192" in text  # ET octet par octet
    assert "0.0.0.255" in text  # wildcard
    assert "= 254 utilisables" in text
    assert "192.168.1.1" in text and "192.168.1.254" in text
    assert "Classe C" in text


def test_explain_ipv4_prefixe_deduit():
    text = explain_ipv4(analyze_ipv4("192.168.1.10"))
    assert "déduit de la classe C" in text


def test_explain_ipv4_30():
    text = explain_ipv4(analyze_ipv4("10.0.0.5/30"))
    assert "= 2 utilisables" in text
    assert "10.0.0.5" in text  # adresse réseau 10.0.0.4, diffusion 10.0.0.7


def test_explain_ipv4_31_et_32():
    assert "RFC 3021" in explain_ipv4(analyze_ipv4("10.0.0.0/31"))
    assert "Hôte unique" in explain_ipv4(analyze_ipv4("10.0.0.1/32"))


def test_explain_ipv6():
    text = explain_ipv6(analyze_ipv6("2001:db8::1/64"))
    assert "2001:0db8:0000:0000:0000:0000:0000:0001" in text
    assert "2^64 = 18 446 744 073 709 551 616" in text
    assert "Réseau : 2001:db8:: (/64)" in text


def test_explain_ipv6_prefixe_non_aligne():
    text = explain_ipv6(analyze_ipv6("2001:db8::1/65"))
    # Le groupe frontière est masqué bit à bit : « ET » avec 1 bits puis 0.
    assert "ET 1000000000000000" in text


def test_explain_flsm_par_nombre():
    plan = flsm_by_count(
        IPv4Network("192.168.10.0/24"), 4, GatewayStrategy.FIRST
    )
    text = explain_flsm(
        plan, mode="count", value=4, strategy=GatewayStrategy.FIRST,
        count_gateway=True,
    )
    assert "2^1 = 2 < 4 ≤ 2^2 = 4" in text
    assert "/24 + 2 = /26" in text
    assert "Sous-réseau 2 : 192.168.10.64/26" in text


def test_explain_flsm_par_hotes():
    plan = flsm_by_hosts(
        IPv4Network("192.168.10.0/24"), 100, GatewayStrategy.FIRST,
        count_gateway=True,
    )
    text = explain_flsm(
        plan, mode="hosts", value=100, strategy=GatewayStrategy.FIRST,
        count_gateway=True,
    )
    assert "100 équipements + 1 passerelle" in text
    assert "2^7 = 128" in text
    assert "192.168.10.128/25" in text


def test_explain_plan_vlsm():
    plan = generate_plan(example_project())
    text = explain_plan(
        plan, strategy=GatewayStrategy.FIRST, count_gateway=True
    )
    assert "Du plus grand au plus petit besoin" in text
    assert "Bâtiment A — Commercial (100)" in text
    assert "100 équipements + 1 passerelle = 101" in text
    assert "2^6 = 64" in text and "142" not in text
    assert "préfixe /25" in text
    assert "Prochain bloc libre : 192.168.10.128" in text
    assert "240 / 256" in text
    assert "192.168.10.240/28" in text  # espace libre du bilan


def test_explain_plan_flsm_nomme():
    project = NetworkProject(
        name="Test",
        network=IPv4Network("192.168.10.0/23"),
        buildings=(Building("A"),),
        departments=(
            Department("Commercial", 100, building="A"),
            Department("Administration", 50, building="A"),
        ),
        method="FLSM",
    )
    plan = generate_plan(project)
    text = explain_plan(
        plan, strategy=GatewayStrategy.FIRST, count_gateway=True
    )
    assert text.startswith("Plan FLSM de 192.168.10.0/23")
    assert "suffisant pour 2 départements" in text
    assert "Administration : 192.168.10.128/25" in text
