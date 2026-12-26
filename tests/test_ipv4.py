"""Tests du moteur IPv4."""

from ipaddress import IPv4Address, IPv4Network

import pytest

from core.ipv4 import analyze, calculate, get_address_class, get_address_type
from core.validation import ValidationError
from models.network import AddressType


def test_reseau_24():
    d = analyze("192.168.1.10/24")
    assert str(d.network_address) == "192.168.1.0"
    assert str(d.broadcast) == "192.168.1.255"
    assert str(d.netmask) == "255.255.255.0"
    assert d.netmask_binary == "11111111.11111111.11111111.00000000"
    assert (d.total_addresses, d.usable_hosts) == (256, 254)
    assert str(d.first_usable) == "192.168.1.1"
    assert str(d.last_usable) == "192.168.1.254"
    assert d.cidr == "192.168.1.0/24"
    assert not d.prefix_assumed


def test_prefixe_hors_frontiere_d_octet():
    d = analyze("172.16.45.200/20")
    assert str(d.network_address) == "172.16.32.0"
    assert str(d.broadcast) == "172.16.47.255"
    assert d.usable_hosts == 4094


def test_slash_30():
    d = analyze("10.0.0.5/30")
    assert str(d.first_usable) == "10.0.0.5"
    assert str(d.last_usable) == "10.0.0.6"
    assert d.usable_hosts == 2


def test_slash_31():
    d = analyze("10.0.0.1/31")
    assert d.broadcast is None
    assert (d.total_addresses, d.usable_hosts) == (2, 2)
    assert str(d.first_usable) == "10.0.0.0"
    assert str(d.last_usable) == "10.0.0.1"


def test_slash_32():
    d = analyze("8.8.8.8/32")
    assert d.broadcast is None
    assert (d.total_addresses, d.usable_hosts) == (1, 1)
    assert d.first_usable == d.last_usable == IPv4Address("8.8.8.8")


def test_slash_0():
    d = analyze("8.8.8.8/0")
    assert str(d.network_address) == "0.0.0.0"
    assert str(d.broadcast) == "255.255.255.255"
    assert d.usable_hosts == 2**32 - 2


@pytest.mark.parametrize("prefix", range(33))
def test_coherence_tous_les_prefixes(prefix):
    """Compare chaque préfixe avec le module standard ipaddress."""
    address = IPv4Address("203.45.167.89")
    d = calculate(address, prefix)
    reference = IPv4Network((address, prefix), strict=False)
    assert d.network_address == reference.network_address
    assert d.netmask == reference.netmask
    assert d.total_addresses == 2 ** (32 - prefix)
    assert d.first_usable in reference and d.last_usable in reference
    assert d.usable_hosts == int(d.last_usable) - int(d.first_usable) + 1


@pytest.mark.parametrize(
    "text, prefix",
    [("10.1.2.3", 8), ("150.1.2.3", 16), ("200.1.2.3", 24), ("230.1.2.3", 32)],
)
def test_sans_prefixe(text, prefix):
    d = analyze(text)
    assert d.prefix == prefix
    assert d.prefix_assumed


@pytest.mark.parametrize(
    "text",
    ["192.168.1.10/255.255.255.0", "192.168.1.10 255.255.255.0", " 192.168.1.10 / 24 "],
)
def test_formats_de_saisie(text):
    assert analyze(text).prefix == 24


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "bonjour",
        "192.168.1",
        "192.168.1.256",
        "192.168.01.1",
        "192.168.1.1/",
        "/24",
        "192.168.1.1/33",
        "192.168.1.1/-1",
        "192.168.1.1/²",
        "192.168.1.1/255.0.255.0",
        "192.168.1.1/0.0.0.255",
        "192.168.1.1/24/8",
        "2001:db8::1/64",
    ],
)
def test_saisies_invalides(text):
    with pytest.raises(ValidationError):
        analyze(text)


@pytest.mark.parametrize(
    "address, expected",
    [
        ("0.0.0.0", "A"),
        ("127.255.255.255", "A"),
        ("128.0.0.0", "B"),
        ("191.255.255.255", "B"),
        ("192.0.0.0", "C"),
        ("223.255.255.255", "C"),
        ("224.0.0.0", "D"),
        ("240.0.0.0", "E"),
    ],
)
def test_classes(address, expected):
    assert get_address_class(IPv4Address(address)) == expected


@pytest.mark.parametrize(
    "address, expected",
    [
        ("8.8.8.8", AddressType.PUBLIC),
        ("10.0.0.1", AddressType.PRIVATE),
        ("172.31.255.255", AddressType.PRIVATE),
        ("172.32.0.1", AddressType.PUBLIC),
        ("192.168.0.1", AddressType.PRIVATE),
        ("100.64.0.1", AddressType.SHARED),
        ("127.0.0.1", AddressType.LOOPBACK),
        ("169.254.10.1", AddressType.LINK_LOCAL),
        ("224.0.0.5", AddressType.MULTICAST),
        ("192.0.2.1", AddressType.DOCUMENTATION),
        ("198.19.0.1", AddressType.BENCHMARKING),
        ("0.0.0.0", AddressType.UNSPECIFIED),
        ("0.1.2.3", AddressType.THIS_NETWORK),
        ("240.0.0.1", AddressType.RESERVED),
        ("255.255.255.255", AddressType.LIMITED_BROADCAST),
    ],
)
def test_types(address, expected):
    assert get_address_type(IPv4Address(address)) == expected
