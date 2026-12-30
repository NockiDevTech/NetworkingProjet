"""Tests du découpage FLSM."""

from ipaddress import IPv4Network

import pytest

from core.flsm import flsm_by_count, flsm_by_hosts, flsm_for_departments
from core.validation import CapacityError, ValidationError
from models.department import Department
from models.plan import GatewayStrategy

PARENT = IPv4Network("192.168.10.0/24")


def test_quatre_sous_reseaux():
    plan = flsm_by_count(PARENT, 4)
    assert [str(s.subnet.network) for s in plan.subnets] == [
        "192.168.10.0/26",
        "192.168.10.64/26",
        "192.168.10.128/26",
        "192.168.10.192/26",
    ]
    assert str(plan.subnets[1].subnet.gateway) == "192.168.10.65"
    assert plan.free_addresses == 0


@pytest.mark.parametrize(
    "count, created, prefix",
    [(1, 1, 24), (2, 2, 25), (3, 4, 26), (5, 8, 27), (64, 64, 30)],
)
def test_arrondi_a_la_puissance_de_2(count, created, prefix):
    plan = flsm_by_count(PARENT, count)
    assert len(plan.subnets) == created
    assert plan.subnets[0].subnet.network.prefixlen == prefix


@pytest.mark.parametrize(
    "hosts, count_gateway, prefix",
    [(50, True, 26), (62, True, 25), (62, False, 26), (253, True, 24)],
)
def test_par_nombre_d_hotes(hosts, count_gateway, prefix):
    plan = flsm_by_hosts(PARENT, hosts, count_gateway=count_gateway)
    assert plan.subnets[0].subnet.network.prefixlen == prefix
    assert len(plan.subnets) == 2 ** (prefix - 24)


def test_sans_passerelle():
    plan = flsm_by_hosts(PARENT, 62, GatewayStrategy.NONE)
    assert len(plan.subnets) == 4
    assert plan.subnets[0].subnet.gateway is None


def test_trop_de_sous_reseaux():
    with pytest.raises(CapacityError):
        flsm_by_count(PARENT, 65)
    with pytest.raises(CapacityError):
        flsm_by_count(IPv4Network("10.0.0.0/8"), 100_000)


def test_trop_d_hotes():
    with pytest.raises(CapacityError):
        flsm_by_hosts(PARENT, 254)


@pytest.mark.parametrize("value", [0, -1, 2.5, True])
def test_valeurs_invalides(value):
    with pytest.raises(ValidationError):
        flsm_by_count(PARENT, value)
    with pytest.raises(ValidationError):
        flsm_by_hosts(PARENT, value)


def test_flsm_pour_departements():
    parent = IPv4Network("192.168.10.0/23")
    plan = flsm_for_departments(parent, [Department("A", 100), Department("B", 10)])
    assert [s.subnet.name for s in plan.subnets] == ["A", "B"]
    assert [s.requested_hosts for s in plan.subnets] == [100, 10]
    assert {s.subnet.network.prefixlen for s in plan.subnets} == {25}
    assert str(plan.subnets[1].subnet.gateway) == "192.168.10.129"


def test_flsm_departements_trop_nombreux_pour_la_taille():
    # 5 départements de 60 hôtes dans un /24 : des blocs de 64 (/26) n'en
    # donnent que 4 ; en portant à 8 blocs (/27), il ne resterait que
    # 30 hôtes utilisables par bloc, moins que les 61 requis.
    departments = [Department(f"D{i}", 60) for i in range(5)]
    with pytest.raises(CapacityError):
        flsm_for_departments(PARENT, departments)


def test_flsm_departements_vides():
    with pytest.raises(ValidationError):
        flsm_for_departments(PARENT, [])
