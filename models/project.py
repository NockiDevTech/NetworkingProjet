"""Modèles du Network Planner : entreprise, bâtiments et projet réseau."""

from dataclasses import dataclass
from ipaddress import IPv4Network

from models.department import Department
from models.plan import GatewayStrategy

METHODS = ("VLSM", "FLSM")


@dataclass(frozen=True)
class Building:
    """Bâtiment d'une entreprise (regroupe des départements)."""

    name: str

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Le nom du bâtiment est obligatoire.")
        object.__setattr__(self, "name", self.name.strip())


@dataclass(frozen=True)
class NetworkProject:
    """Projet réseau complet : une entreprise, ses bâtiments et leurs besoins."""

    name: str
    network: IPv4Network
    buildings: tuple[Building, ...]
    departments: tuple[Department, ...]
    method: str = "VLSM"
    strategy: GatewayStrategy = GatewayStrategy.FIRST
    count_gateway: bool = True

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Le nom de l'entreprise est obligatoire.")
        object.__setattr__(self, "name", self.name.strip())
        if self.method not in METHODS:
            raise ValueError(
                f"Méthode inconnue : « {self.method} » (VLSM ou FLSM)."
            )
        if not self.buildings:
            raise ValueError("Le projet doit contenir au moins un bâtiment.")
        names = [building.name.casefold() for building in self.buildings]
        if len(set(names)) != len(names):
            raise ValueError("Le projet contient des bâtiments en double.")
        if not self.departments:
            raise ValueError("Le projet doit contenir au moins un département.")
