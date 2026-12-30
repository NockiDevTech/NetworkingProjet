"""Tests du moteur IPv6 et de la validation IPv6."""

from ipaddress import IPv6Address, IPv6Network

import pytest

from core.ipv6 import analyze, calculate, compress, expand, get_ipv6_address_type
from core.validation import ValidationError
from models.network import IPv6AddressType


def test_bloc_en_64():
    d = analyze("2001:db8::1/64")
    assert d.canonical == "2001:db8::1"
    assert str(d.network_address) == "2001:db8::"
    assert d.cidr == "2001:db8::/64"
    assert d.total_addresses == 2**64
    assert d.usable_addresses == 2**64
    assert str(d.first_address) == "2001:db8::"
    assert str(d.last_address) == "2001:db8::ffff:ffff:ffff:ffff"
    assert d.address_type is IPv6AddressType.DOCUMENTATION
    assert not d.prefix_assumed


def test_compression_canonique():
    d = analyze("2001:0DB8:0000:0000:0000:FF00:0042:8329/128")
    assert d.canonical == "2001:db8::ff00:42:8329"
    assert compress("2001:0DB8:0000:0000:0000:FF00:0042:8329") == "2001:db8::ff00:42:8329"


def test_decompression():
    assert expand("2001:db8::1") == "2001:0db8:0000:0000:0000:0000:0000:0001"
    assert analyze("2001:db8::1/64").expanded == (
        "2001:0db8:0000:0000:0000:0000:0000:0001"
    )


def test_sans_prefixe_hote_unique():
    d = analyze("2606:4700:4700::1111")
    assert d.prefix == 128
    assert d.prefix_assumed
    assert d.total_addresses == 1
    assert d.first_address == d.last_address == IPv6Address("2606:4700:4700::1111")


@pytest.mark.parametrize("prefix", [0, 1, 32, 48, 64, 96, 127, 128])
def test_coherence_avec_ipaddress(prefix):
    address = IPv6Address("2a01:4f8:1c1a:5c6d:1234:5678:9abc:def0")
    d = calculate(address, prefix)
    reference = IPv6Network((address, prefix), strict=False)
    assert d.network_address == reference.network_address
    assert d.total_addresses == 2 ** (128 - prefix)
    assert d.first_address == reference.network_address
    assert d.last_address == reference.broadcast_address
    assert int(d.last_address) - int(d.first_address) + 1 == d.total_addresses


@pytest.mark.parametrize(
    "address, expected",
    [
        ("::", IPv6AddressType.UNSPECIFIED),
        ("::1", IPv6AddressType.LOOPBACK),
        ("fe80::1", IPv6AddressType.LINK_LOCAL),
        ("febf::1", IPv6AddressType.LINK_LOCAL),
        ("fc00::1", IPv6AddressType.UNIQUE_LOCAL),
        ("fd12:3456::1", IPv6AddressType.UNIQUE_LOCAL),
        ("ff02::1", IPv6AddressType.MULTICAST),
        ("2001:db8::1", IPv6AddressType.DOCUMENTATION),
        ("2001:2::1", IPv6AddressType.BENCHMARKING),
        ("2001::1", IPv6AddressType.PROTOCOL),
        ("2606:4700:4700::1111", IPv6AddressType.GLOBAL),
        ("3fff::1", IPv6AddressType.GLOBAL),
        ("0100::1", IPv6AddressType.RESERVED),
    ],
)
def test_types(address, expected):
    assert get_ipv6_address_type(IPv6Address(address)) is expected


@pytest.mark.parametrize(
    "text",
    [
        "",
        "   ",
        "bonjour",
        "192.168.1.1/24",
        "2001:db8:::1",
        "2001:db8::1/129",
        "2001:db8::1/-1",
        "2001:db8::1/abc",
        "2001:db8::1/",
        "/64",
        "2001:db8::1/64/8",
        "12345::1",
    ],
)
def test_saisies_invalides(text):
    with pytest.raises(ValidationError):
        analyze(text)


@pytest.mark.parametrize("helper", [compress, expand])
def test_helpers_invalides(helper):
    with pytest.raises(ValidationError):
        helper("pas-une-ipv6")
