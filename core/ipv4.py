"""Moteur de calcul IPv4 (indépendant de toute interface)."""

from dataclasses import replace
from ipaddress import IPv4Address, IPv4Network

from core.validation import parse_ipv4_input
from models.network import AddressType, IPv4Details

# L'ordre compte : les blocs les plus précis sont testés en premier.
_SPECIAL_BLOCKS: tuple[tuple[IPv4Network, AddressType], ...] = tuple(
    (IPv4Network(block), kind)
    for block, kind in (
        ("0.0.0.0/32", AddressType.UNSPECIFIED),
        ("255.255.255.255/32", AddressType.LIMITED_BROADCAST),
        ("192.0.0.0/24", AddressType.PROTOCOL),
        ("192.0.2.0/24", AddressType.DOCUMENTATION),
        ("198.51.100.0/24", AddressType.DOCUMENTATION),
        ("203.0.113.0/24", AddressType.DOCUMENTATION),
        ("192.168.0.0/16", AddressType.PRIVATE),
        ("169.254.0.0/16", AddressType.LINK_LOCAL),
        ("198.18.0.0/15", AddressType.BENCHMARKING),
        ("172.16.0.0/12", AddressType.PRIVATE),
        ("100.64.0.0/10", AddressType.SHARED),
        ("0.0.0.0/8", AddressType.THIS_NETWORK),
        ("10.0.0.0/8", AddressType.PRIVATE),
        ("127.0.0.0/8", AddressType.LOOPBACK),
        ("224.0.0.0/4", AddressType.MULTICAST),
        ("240.0.0.0/4", AddressType.RESERVED),
    )
)


def get_address_class(address: IPv4Address) -> str:
    """Classe historique (A à E) d'après le premier octet."""
    first_octet = address.packed[0]
    if first_octet < 128:
        return "A"
    if first_octet < 192:
        return "B"
    if first_octet < 224:
        return "C"
    if first_octet < 240:
        return "D"
    return "E"


def get_address_type(address: IPv4Address) -> AddressType:
    """Catégorie de l'adresse (privée, publique, loopback, etc.)."""
    for block, kind in _SPECIAL_BLOCKS:
        if address in block:
            return kind
    return AddressType.PUBLIC


def default_prefix(address: IPv4Address) -> int:
    """Préfixe supposé quand l'utilisateur n'en donne pas (classes A, B, C)."""
    return {"A": 8, "B": 16, "C": 24}.get(get_address_class(address), 32)


def to_binary(address: IPv4Address) -> str:
    """Écriture binaire pointée d'une adresse ou d'un masque."""
    return ".".join(f"{octet:08b}" for octet in address.packed)


def calculate(address: IPv4Address, prefix: int) -> IPv4Details:
    """Calcule toutes les caractéristiques du réseau contenant ``address``."""
    network = IPv4Network((address, prefix), strict=False)
    total = network.num_addresses

    if prefix <= 30:
        broadcast = network.broadcast_address
        first = network.network_address + 1
        last = network.broadcast_address - 1
        usable = total - 2
    else:
        # /31 : liaison point à point (RFC 3021). /32 : hôte unique.
        broadcast = None
        first = network.network_address
        last = network.broadcast_address
        usable = total

    return IPv4Details(
        address=address,
        network_address=network.network_address,
        broadcast=broadcast,
        netmask=network.netmask,
        netmask_binary=to_binary(network.netmask),
        prefix=prefix,
        total_addresses=total,
        usable_hosts=usable,
        first_usable=first,
        last_usable=last,
        address_class=get_address_class(address),
        address_type=get_address_type(address),
    )


def analyze(text: str) -> IPv4Details:
    """Point d'entrée du calculateur : analyse une saisie utilisateur.

    Lève ``core.validation.ValidationError`` si la saisie est invalide.
    """
    address, prefix = parse_ipv4_input(text)
    if prefix is None:
        details = calculate(address, default_prefix(address))
        return replace(details, prefix_assumed=True)
    return calculate(address, prefix)
