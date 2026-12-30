"""Modèles de données liés aux réseaux IPv4 et IPv6 (aucun calcul ici)."""

from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Address, IPv6Address


class AddressType(str, Enum):
    """Catégorie d'une adresse IPv4 (registre IANA des usages spéciaux)."""

    PUBLIC = "Publique"
    PRIVATE = "Privée (RFC 1918)"
    SHARED = "Partagée CGNAT (RFC 6598)"
    LOOPBACK = "Loopback"
    LINK_LOCAL = "Link-local (APIPA)"
    MULTICAST = "Multicast"
    DOCUMENTATION = "Documentation (RFC 5737)"
    BENCHMARKING = "Tests de performance (RFC 2544)"
    PROTOCOL = "Affectation protocolaire IETF"
    THIS_NETWORK = "Réseau courant (0.0.0.0/8)"
    UNSPECIFIED = "Non spécifiée"
    LIMITED_BROADCAST = "Broadcast limité"
    RESERVED = "Réservée"


@dataclass(frozen=True)
class IPv4Details:
    """Résultat complet du calculateur IPv4.

    ``broadcast`` vaut None pour les préfixes /31 et /32, qui n'ont pas
    d'adresse de diffusion. ``prefix_assumed`` indique que l'utilisateur
    n'a pas saisi de préfixe et qu'il a été déduit de la classe.
    """

    address: IPv4Address
    network_address: IPv4Address
    broadcast: IPv4Address | None
    netmask: IPv4Address
    netmask_binary: str
    prefix: int
    total_addresses: int
    usable_hosts: int
    first_usable: IPv4Address
    last_usable: IPv4Address
    address_class: str
    address_type: AddressType
    prefix_assumed: bool = False

    @property
    def cidr(self) -> str:
        """Réseau en notation CIDR, par exemple ``192.168.1.0/24``."""
        return f"{self.network_address}/{self.prefix}"


class IPv6AddressType(str, Enum):
    """Catégorie d'une adresse IPv6 (registre IANA des usages spéciaux)."""

    GLOBAL = "Unicast global"
    UNIQUE_LOCAL = "Local unique (ULA, fc00::/7)"
    LINK_LOCAL = "Link-local (fe80::/10)"
    LOOPBACK = "Loopback"
    MULTICAST = "Multicast (ff00::/8)"
    DOCUMENTATION = "Documentation (2001:db8::/32)"
    BENCHMARKING = "Tests de performance (2001:2::/48)"
    PROTOCOL = "Affectations protocolaires IETF (2001::/23)"
    UNSPECIFIED = "Non spécifiée"
    RESERVED = "Réservée"


@dataclass(frozen=True)
class IPv6Details:
    """Résultat complet du calculateur IPv6.

    En IPv6 il n'y a pas d'adresse de broadcast : la première adresse du
    bloc est l'adresse réseau (premier) et la dernière est la plus haute
    du préfixe. ``prefix_assumed`` indique que l'utilisateur n'a pas saisi
    de préfixe et qu'il a été fixé à /128 (hôte unique).
    """

    address: IPv6Address
    expanded: str
    network_address: IPv6Address
    prefix: int
    total_addresses: int
    first_address: IPv6Address
    last_address: IPv6Address
    address_type: IPv6AddressType
    prefix_assumed: bool = False

    @property
    def canonical(self) -> str:
        """Adresse en forme canonique compressée, ex. ``2001:db8::1``."""
        return str(self.address)

    @property
    def cidr(self) -> str:
        """Réseau en notation CIDR, par exemple ``2001:db8::/64``."""
        return f"{self.network_address}/{self.prefix}"

    @property
    def usable_addresses(self) -> int:
        """Adresses utilisables : en IPv6, tout le bloc est utilisable."""
        return self.total_addresses
