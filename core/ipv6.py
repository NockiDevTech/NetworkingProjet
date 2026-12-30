"""Moteur de calcul IPv6 (indépendant de toute interface)."""

from dataclasses import replace
from ipaddress import IPv6Address, IPv6Network

from core.validation import parse_ipv6_address, parse_ipv6_input
from models.network import IPv6AddressType, IPv6Details

# Sans préfixe saisi, l'adresse est traitée comme un hôte unique (/128).
DEFAULT_PREFIX = 128

# L'ordre compte : les blocs les plus précis sont testés en premier.
_SPECIAL_BLOCKS: tuple[tuple[IPv6Network, IPv6AddressType], ...] = tuple(
    (IPv6Network(block), kind)
    for block, kind in (
        ("::/128", IPv6AddressType.UNSPECIFIED),
        ("::1/128", IPv6AddressType.LOOPBACK),
        ("2001:db8::/32", IPv6AddressType.DOCUMENTATION),
        ("2001:2::/48", IPv6AddressType.BENCHMARKING),
        ("2001::/23", IPv6AddressType.PROTOCOL),
        ("ff00::/8", IPv6AddressType.MULTICAST),
        ("fe80::/10", IPv6AddressType.LINK_LOCAL),
        ("fc00::/7", IPv6AddressType.UNIQUE_LOCAL),
        ("2000::/3", IPv6AddressType.GLOBAL),
    )
)


def get_ipv6_address_type(address: IPv6Address) -> IPv6AddressType:
    """Catégorie de l'adresse (globale, link-local, loopback, etc.)."""
    for block, kind in _SPECIAL_BLOCKS:
        if address in block:
            return kind
    return IPv6AddressType.RESERVED


def compress(text: str) -> str:
    """Forme canonique compressée d'une adresse IPv6, ex. ``2001:db8::1``."""
    return str(parse_ipv6_address(text))


def expand(text: str) -> str:
    """Forme décompressée (8 groupes de 4 hexadécimaux) d'une adresse IPv6."""
    return parse_ipv6_address(text).exploded


def calculate(address: IPv6Address, prefix: int) -> IPv6Details:
    """Calcule toutes les caractéristiques du bloc contenant ``address``."""
    network = IPv6Network((address, prefix), strict=False)
    return IPv6Details(
        address=address,
        expanded=address.exploded,
        network_address=network.network_address,
        prefix=prefix,
        total_addresses=network.num_addresses,
        first_address=network.network_address,
        last_address=network.broadcast_address,
        address_type=get_ipv6_address_type(address),
    )


def analyze(text: str) -> IPv6Details:
    """Point d'entrée du calculateur IPv6 : analyse une saisie utilisateur.

    Lève ``core.validation.ValidationError`` si la saisie est invalide.
    Sans préfixe, un /128 (hôte unique) est supposé.
    """
    address, prefix = parse_ipv6_input(text)
    if prefix is None:
        details = calculate(address, DEFAULT_PREFIX)
        return replace(details, prefix_assumed=True)
    return calculate(address, prefix)
