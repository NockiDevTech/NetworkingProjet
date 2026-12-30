"""Modèles du planificateur de routage : routes statiques saisies.

Les routes connectées ne sont pas stockées : elles se déduisent des
interfaces IP des routeurs de la topologie (voir ``core.routing``). Seules
les routes statiques — dont la route par défaut ``0.0.0.0/0`` — sont
saisies par l'utilisateur et persistées avec le projet.
"""

from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv4Interface, IPv4Network


def parse_destination(text: str) -> str:
    """Valide un réseau de destination (« IP/préfixe ») ; forme canonique."""
    try:
        return str(IPv4Interface(text.strip()).network)
    except (ValueError, AttributeError) as error:
        raise ValueError(
            f"Destination invalide : « {text} » (format réseau/préfixe attendu)."
        ) from error


def parse_next_hop(text: str) -> str:
    """Valide l'adresse du saut suivant ; forme canonique."""
    try:
        return str(IPv4Address(text.strip()))
    except (ValueError, AttributeError) as error:
        raise ValueError(
            f"Saut suivant invalide : « {text} » (adresse IPv4 attendue)."
        ) from error


@dataclass
class StaticRoute:
    """Route statique d'un routeur : destination + saut suivant."""

    device_id: int
    destination: str
    next_hop: str

    def __post_init__(self) -> None:
        self.destination = parse_destination(self.destination)
        self.next_hop = parse_next_hop(self.next_hop)

    @property
    def network(self) -> IPv4Network:
        return IPv4Network(self.destination)

    @property
    def is_default(self) -> bool:
        return self.network.prefixlen == 0


@dataclass
class RoutingData:
    """Ensemble des routes statiques saisies (toutes topologies confondues)."""

    routes: list[StaticRoute] = field(default_factory=list)

    def routes_for(self, device_id: int) -> list[StaticRoute]:
        return [r for r in self.routes if r.device_id == device_id]

    def add_route(
        self, device_id: int, destination: str, next_hop: str
    ) -> StaticRoute:
        """Ajoute une route (validée, sans doublon ni double défaut)."""
        route = StaticRoute(device_id, destination, next_hop)
        for existing in self.routes_for(device_id):
            if existing.destination == route.destination:
                if route.is_default:
                    raise ValueError("Ce routeur a déjà une route par défaut.")
                raise ValueError(
                    f"Destination déjà présente : {route.destination}."
                )
        self.routes.append(route)
        return route

    def remove_route(self, index: int) -> bool:
        if 0 <= index < len(self.routes):
            del self.routes[index]
            return True
        return False

    def prune(self, valid_device_ids: set[int]) -> None:
        """Retire les routes d'équipements supprimés ou devenus absents."""
        self.routes = [r for r in self.routes if r.device_id in valid_device_ids]

    def to_dict(self) -> dict:
        return {
            "routes": [
                {
                    "device_id": r.device_id,
                    "destination": r.destination,
                    "next_hop": r.next_hop,
                }
                for r in self.routes
            ]
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "RoutingData":
        """Reconstruit les routes ; les entrées invalides sont ignorées."""
        result = cls()
        if not data:
            return result
        for raw in data.get("routes", []):
            try:
                result.routes.append(
                    StaticRoute(
                        int(raw["device_id"]),
                        str(raw["destination"]),
                        str(raw["next_hop"]),
                    )
                )
            except (KeyError, TypeError, ValueError):
                continue
        return result
