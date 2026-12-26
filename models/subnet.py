"""Modèle d'un sous-réseau attribué dans un plan d'adressage."""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Network


@dataclass(frozen=True)
class Subnet:
    """Sous-réseau nommé, avec une passerelle facultative."""

    name: str
    network: IPv4Network
    gateway: IPv4Address | None = None

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Le nom du sous-réseau est obligatoire.")
        if self.gateway is None:
            return
        if self.gateway not in self.network:
            raise ValueError(
                f"La passerelle {self.gateway} n'appartient pas à {self.network}."
            )
        # En /31 et /32 toutes les adresses sont utilisables (RFC 3021).
        reserved = (self.network.network_address, self.network.broadcast_address)
        if self.network.prefixlen <= 30 and self.gateway in reserved:
            raise ValueError(
                "La passerelle ne peut pas être l'adresse réseau ou broadcast."
            )

    def overlaps(self, other: "Subnet") -> bool:
        """Vrai si les deux sous-réseaux partagent au moins une adresse."""
        return self.network.overlaps(other.network)
