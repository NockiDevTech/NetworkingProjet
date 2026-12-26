"""Tests du découpage VLSM."""

import random
from ipaddress import IPv4Network
from itertools import combinations

import pytest

from core.subnetting import check_no_overlap, prefix_for_hosts
from core.validation import CapacityError, ValidationError
from core.vlsm import plan_vlsm
from models.department import Department
from models.plan import GatewayStrategy

PARENT = IPv4Network("192.168.10.0/24")


def departments(*sizes):
    return [Department(f"D{i}", size) for i, size in enumerate(sizes)]


def test_exemple_du_cahier_des_charges():
    # Saisie volontairement dans le désordre.
    plan = plan_vlsm(
        PARENT,
        [
            Department("Serveurs", 10),
            Department("Commercial", 100),
            Department("Informatique", 25),
            Department("Administration", 50),
        ],
    )
    result = [
        (s.subnet.name, str(s.subnet.network), str(s.subnet.gateway))
        for s in plan.subnets
    ]
    assert result == [
        ("Commercial", "192.168.10.0/25", "192.168.10.1"),
        ("Administration", "192.168.10.128/26", "192.168.10.129"),
        ("Informatique", "192.168.10.192/27", "192.168.10.193"),
        ("Serveurs", "192.168.10.224/28", "192.168.10.225"),
    ]
    assert [str(b) for b in plan.free_blocks] == ["192.168.10.240/28"]
    assert (plan.allocated_addresses, plan.free_addresses) == (240, 16)
    assert plan.utilization == pytest.approx(93.75)


@pytest.mark.parametrize(
    "usable, prefix",
    [(1, 30), (2, 30), (3, 29), (62, 26), (63, 25), (254, 24), (255, 23)],
)
def test_prefixe_aux_limites(usable, prefix):
    assert prefix_for_hosts(usable) == prefix


def test_option_passerelle_en_supplement():
    extra = plan_vlsm(PARENT, departments(126), count_gateway=True)
    included = plan_vlsm(PARENT, departments(126), count_gateway=False)
    assert extra.subnets[0].subnet.network.prefixlen == 24
    assert included.subnets[0].subnet.network.prefixlen == 25


def test_strategies_de_passerelle():
    last = plan_vlsm(PARENT, departments(10), GatewayStrategy.LAST)
    assert str(last.subnets[0].subnet.gateway) == "192.168.10.14"
    none = plan_vlsm(PARENT, departments(14), GatewayStrategy.NONE)
    assert none.subnets[0].subnet.gateway is None
    assert none.subnets[0].subnet.network.prefixlen == 28


def test_remplissage_exact():
    plan = plan_vlsm(PARENT, departments(125, 125))
    assert plan.free_addresses == 0
    assert plan.free_blocks == ()


@pytest.mark.parametrize("sizes", [(254,), (125, 125, 1), (10**12,)])
def test_depassement_de_capacite(sizes):
    with pytest.raises(CapacityError):
        plan_vlsm(PARENT, departments(*sizes))


@pytest.mark.parametrize(
    "items",
    [
        [],
        [Department("IT", 5), Department(" it ", 5)],
        [Department("A", 5, vlan_id=10), Department("B", 5, vlan_id=10)],
    ],
)
def test_departements_invalides(items):
    with pytest.raises(ValidationError):
        plan_vlsm(PARENT, items)


@pytest.mark.parametrize(
    "networks",
    [
        ["192.168.10.0/25", "192.168.10.64/26"],
        ["192.168.10.0/24", "192.168.10.64/26", "192.168.10.128/26"],
        ["192.168.10.0/26", "192.168.10.0/26"],
        ["192.168.11.0/26"],
    ],
)
def test_chevauchement_et_debordement_detectes(networks):
    with pytest.raises(ValueError):
        check_no_overlap(PARENT, [IPv4Network(n) for n in networks])


def test_invariants_sur_des_besoins_aleatoires():
    rng = random.Random(2026)
    parent = IPv4Network("10.20.0.0/20")
    succes = 0
    for _ in range(300):
        items = departments(*(rng.randint(1, 700) for _ in range(rng.randint(1, 12))))
        needed = sum(2 ** (32 - prefix_for_hosts(d.host_count + 1)) for d in items)
        if needed > parent.num_addresses:
            with pytest.raises(CapacityError):
                plan_vlsm(parent, items)
            continue
        plan = plan_vlsm(parent, items)
        succes += 1
        networks = [s.subnet.network for s in plan.subnets]
        assert all(n.subnet_of(parent) for n in networks)
        assert not any(a.overlaps(b) for a, b in combinations(networks, 2))
        for s in plan.subnets:
            assert s.details.usable_hosts >= s.requested_hosts + 1
        free = sum(b.num_addresses for b in plan.free_blocks)
        assert free == plan.free_addresses
    assert succes > 50
