"""Modèles de données liés à un réseau IPv4 (aucun calcul ici)."""

from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Address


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
