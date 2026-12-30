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


@dataclass(frozen=True)
class ProjectSummary:
    """Résumé d'un projet sauvegardé (liste des projets récents)."""

    id: int
    name: str
    network: str
    method: str
    updated_at: str


@dataclass(frozen=True)
class HistoryEntry:
    """Entrée de l'historique (enregistrement, ouverture, génération…)."""

    id: int
    project_id: int | None
    action: str
    detail: str
    created_at: str


def example_project() -> NetworkProject:
    """Projet d'exemple présenté au premier lancement (celui de la maquette)."""
    return NetworkProject(
        name="Réseau Entreprise",
        network=IPv4Network("192.168.10.0/24"),
        buildings=(Building("Bâtiment A"), Building("Bâtiment B")),
        departments=(
            Department("Commercial", 100, vlan_id=10, dhcp=True, building="Bâtiment A"),
            Department("Administration", 50, vlan_id=20, building="Bâtiment A"),
            Department("Informatique", 25, vlan_id=30, building="Bâtiment B"),
            Department("Serveurs", 10, vlan_id=40, dhcp=True, building="Bâtiment B"),
        ),
    )
