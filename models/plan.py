"""Modèles d'un plan d'adressage (résultat de FLSM ou VLSM)."""

from dataclasses import dataclass
from enum import Enum
from ipaddress import IPv4Network

from models.network import IPv4Details
from models.subnet import Subnet


class GatewayStrategy(str, Enum):
    """Choix de l'adresse attribuée à la passerelle."""

    FIRST = "Première adresse utilisable"
    LAST = "Dernière adresse utilisable"
    NONE = "Aucune passerelle"


@dataclass(frozen=True)
class PlannedSubnet:
    """Sous-réseau attribué, avec ses caractéristiques calculées."""

    subnet: Subnet
    details: IPv4Details
    requested_hosts: int | None = None


@dataclass(frozen=True)
class AddressPlan:
    """Plan d'adressage complet d'un réseau principal."""

    method: str
    parent: IPv4Network
    subnets: tuple[PlannedSubnet, ...]
    free_blocks: tuple[IPv4Network, ...] = ()

    @property
    def allocated_addresses(self) -> int:
        """Nombre d'adresses réservées par les sous-réseaux."""
        return sum(item.subnet.network.num_addresses for item in self.subnets)

    @property
    def free_addresses(self) -> int:
        """Nombre d'adresses encore libres dans le réseau principal."""
        return self.parent.num_addresses - self.allocated_addresses

    @property
    def utilization(self) -> float:
        """Pourcentage du réseau principal attribué."""
        return 100 * self.allocated_addresses / self.parent.num_addresses
