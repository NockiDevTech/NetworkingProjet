"""Tests des modèles et du point d'entrée console."""

from ipaddress import IPv4Address, IPv4Network

import pytest

from main import main
from models.department import Department
from models.subnet import Subnet


def test_departement_valide():
    assert Department("Commercial", 100, vlan_id=10).host_count == 100


@pytest.mark.parametrize(
    "kwargs",
    [
        {"name": " ", "host_count": 5},
        {"name": "IT", "host_count": 0},
        {"name": "IT", "host_count": 2.5},
        {"name": "IT", "host_count": True},
        {"name": "IT", "host_count": 5, "vlan_id": 4095},
    ],
)
def test_departement_invalide(kwargs):
    with pytest.raises(ValueError):
        Department(**kwargs)


@pytest.mark.parametrize("gateway", ["192.168.2.1", "192.168.1.0", "192.168.1.255"])
def test_passerelle_invalide(gateway):
    with pytest.raises(ValueError):
        Subnet("LAN", IPv4Network("192.168.1.0/24"), IPv4Address(gateway))


def test_passerelle_en_slash_31():
    subnet = Subnet("P2P", IPv4Network("10.0.0.0/31"), IPv4Address("10.0.0.0"))
    assert subnet.gateway == IPv4Address("10.0.0.0")


def test_chevauchement():
    a = Subnet("A", IPv4Network("192.168.1.0/25"))
    b = Subnet("B", IPv4Network("192.168.1.128/25"))
    c = Subnet("C", IPv4Network("192.168.1.0/24"))
    assert not a.overlaps(b)
    assert a.overlaps(c)


def test_main_ok(capsys):
    assert main(["192.168.1.10/24"]) == 0
    assert "192.168.1.255" in capsys.readouterr().out


def test_main_erreur(capsys):
    assert main(["999.1.1.1"]) == 1
    assert "Erreur" in capsys.readouterr().err
