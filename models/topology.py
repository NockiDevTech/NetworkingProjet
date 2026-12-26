"""Modèles du concepteur de topologie : équipements, interfaces, liens.

Une topologie associe des équipements (routeurs, switches, serveurs,
clients) reliés par des interfaces. Chaque interface peut porter un
VLAN et une adresse IP ; les liens sont symétriques (les deux
extrémités se connaissent).
"""

from dataclasses import dataclass, field
from enum import Enum
from ipaddress import IPv4Interface


class DeviceKind(Enum):
    """Types d'équipements du concepteur."""

    ROUTER = "Routeur"
    SWITCH = "Switch"
    SERVER = "Serveur"
    CLIENT = "Client"


_KIND_PREFIX = {
    DeviceKind.ROUTER: "Routeur",
    DeviceKind.SWITCH: "Switch",
    DeviceKind.SERVER: "Serveur",
    DeviceKind.CLIENT: "Client",
}

# Nombre d'interfaces créées par défaut à l'ajout d'un équipement.
_DEFAULT_INTERFACES = {
    DeviceKind.ROUTER: 2,
    DeviceKind.SWITCH: 2,
    DeviceKind.SERVER: 1,
    DeviceKind.CLIENT: 1,
}


def interface_name(kind: DeviceKind, index: int) -> str:
    """Nom conventionnel de la ``index``-ième interface (1-based)."""
    if kind in (DeviceKind.ROUTER, DeviceKind.SWITCH):
        return f"GigabitEthernet0/{index - 1}"
    return f"Ethernet{index - 1}"


def parse_interface_ip(text: str) -> str:
    """Valide « IP » ou « IP/préfixe » et retourne la forme canonique."""
    return str(IPv4Interface(text.strip()))


@dataclass
class Interface:
    """Une interface d'équipement : VLAN, adresse IP, équipement relié."""

    name: str
    vlan_id: int | None = None
    ip: str | None = None
    peer_device_id: int | None = None
    peer_interface: str | None = None

    def __post_init__(self) -> None:
        if self.vlan_id is not None and not 1 <= self.vlan_id <= 4094:
            raise ValueError(f"VLAN invalide : {self.vlan_id} (1 à 4094 attendu).")
        if self.ip is not None:
            self.ip = parse_interface_ip(self.ip)

    @property
    def linked(self) -> bool:
        return self.peer_device_id is not None


@dataclass
class Device:
    """Un équipement du schéma, avec sa position sur le canevas."""

    id: int
    name: str
    kind: DeviceKind
    x: float = 0.0
    y: float = 0.0
    interfaces: list[Interface] = field(default_factory=list)

    def interface(self, name: str) -> Interface | None:
        for iface in self.interfaces:
            if iface.name == name:
                return iface
        return None

    def first_free_interface(self) -> Interface | None:
        for iface in self.interfaces:
            if not iface.linked:
                return iface
        return None


@dataclass
class Topology:
    """Ensemble des équipements et de leurs interconnexions."""

    devices: list[Device] = field(default_factory=list)
    _next_id: int = 1

    # -- équipements -----------------------------------------------------------

    def device(self, device_id: int) -> Device | None:
        for device in self.devices:
            if device.id == device_id:
                return device
        return None

    def _unique_name(self, base: str) -> str:
        taken = {d.name.casefold() for d in self.devices}
        if base.casefold() not in taken:
            return base
        index = 2
        while f"{base} {index}".casefold() in taken:
            index += 1
        return f"{base} {index}"

    def add_device(
        self, kind: DeviceKind, x: float = 0.0, y: float = 0.0
    ) -> Device:
        """Ajoute un équipement (nom unique automatique, interfaces par défaut)."""
        name = self._unique_name(_KIND_PREFIX[kind])
        device = Device(
            id=self._next_id,
            name=name,
            kind=kind,
            x=float(x),
            y=float(y),
        )
        self._next_id += 1
        for index in range(1, _DEFAULT_INTERFACES[kind] + 1):
            device.interfaces.append(Interface(interface_name(kind, index)))
        self.devices.append(device)
        return device

    def remove_device(self, device_id: int) -> bool:
        """Retire un équipement et déconnecte toutes ses interfaces."""
        device = self.device(device_id)
        if device is None:
            return False
        for peer_id, _name in (
            (i.peer_device_id, i.peer_interface) for i in device.interfaces if i.linked
        ):
            peer = self.device(peer_id)
            if peer is not None:
                iface = peer.interface(_name)
                if iface is not None:
                    iface.peer_device_id = None
                    iface.peer_interface = None
        self.devices = [d for d in self.devices if d.id != device_id]
        return True

    def rename_device(self, device_id: int, new_name: str) -> None:
        """Renomme (nom unique, insensible à la casse) ou lève ``ValueError``."""
        device = self.device(device_id)
        if device is None:
            raise ValueError("Équipement introuvable.")
        cleaned = new_name.strip()
        if not cleaned:
            raise ValueError("Le nom ne peut pas être vide.")
        for other in self.devices:
            if other.id != device_id and other.name.casefold() == cleaned.casefold():
                raise ValueError(f"Un équipement nommé « {cleaned} » existe déjà.")
        device.name = cleaned

    # -- interfaces --------------------------------------------------------------

    def add_interface(self, device_id: int) -> Interface | None:
        """Ajoute l'interface suivante libre (nom conventionnel)."""
        device = self.device(device_id)
        if device is None:
            return None
        index = len(device.interfaces) + 1
        while device.interface(interface_name(device.kind, index)) is not None:
            index += 1
        iface = Interface(interface_name(device.kind, index))
        device.interfaces.append(iface)
        return iface

    def remove_interface(self, device_id: int, iface_name: str) -> bool:
        """Retire une interface (et son lien éventuel)."""
        device = self.device(device_id)
        if device is None:
            return False
        iface = device.interface(iface_name)
        if iface is None:
            return False
        self.disconnect(device_id, iface_name)
        device.interfaces = [i for i in device.interfaces if i.name != iface_name]
        return True

    def interface_for_link(self, device_id: int) -> Interface | None:
        """Interface libre existante, ou une neuve si toutes sont reliées."""
        device = self.device(device_id)
        if device is None:
            return None
        return device.first_free_interface() or self.add_interface(device_id)

    # -- liens ---------------------------------------------------------------------

    def connect(
        self, device_a: int, iface_a: str, device_b: int, iface_b: str
    ) -> None:
        """Relie deux interfaces (symétrique)."""
        a_device, b_device = self.device(device_a), self.device(device_b)
        if a_device is None or b_device is None:
            raise ValueError("Équipement introuvable.")
        a_iface, b_iface = a_device.interface(iface_a), b_device.interface(iface_b)
        if a_iface is None or b_iface is None:
            raise ValueError("Interface introuvable.")
        if a_iface.linked or b_iface.linked:
            raise ValueError("Une de ces interfaces est déjà reliée.")
        a_iface.peer_device_id, a_iface.peer_interface = device_b, iface_b
        b_iface.peer_device_id, b_iface.peer_interface = device_a, iface_a

    def disconnect(self, device_id: int, iface_name: str) -> bool:
        """Coupe le lien d'une interface (des deux côtés)."""
        device = self.device(device_id)
        if device is None:
            return False
        iface = device.interface(iface_name)
        if iface is None or not iface.linked:
            return False
        peer = self.device(iface.peer_device_id)
        if peer is not None:
            peer_iface = peer.interface(iface.peer_interface)
            if peer_iface is not None:
                peer_iface.peer_device_id = None
                peer_iface.peer_interface = None
        iface.peer_device_id = None
        iface.peer_interface = None
        return True

    def links(self) -> list[tuple[Device, Interface, Device, Interface]]:
        """Paires reliées, chacune une seule fois (id croissant)."""
        result: list[tuple[Device, Interface, Device, Interface]] = []
        for device in self.devices:
            for iface in device.interfaces:
                if iface.linked and device.id < iface.peer_device_id:
                    peer = self.device(iface.peer_device_id)
                    if peer is not None:
                        peer_iface = peer.interface(iface.peer_interface)
                        if peer_iface is not None:
                            result.append((device, iface, peer, peer_iface))
        return result

    # -- sérialisation ---------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "next_id": self._next_id,
            "devices": [
                {
                    "id": d.id,
                    "name": d.name,
                    "kind": d.kind.value,
                    "x": d.x,
                    "y": d.y,
                    "interfaces": [
                        {
                            "name": i.name,
                            "vlan_id": i.vlan_id,
                            "ip": i.ip,
                            "peer_device_id": i.peer_device_id,
                            "peer_interface": i.peer_interface,
                        }
                        for i in d.interfaces
                    ],
                }
                for d in self.devices
            ],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Topology":
        """Reconstruit une topologie ; les liens orphelins sont ignorés."""
        topology = cls()
        max_id = 0
        for raw in data.get("devices", []):
            device = Device(
                id=int(raw["id"]),
                name=str(raw["name"]),
                kind=DeviceKind(str(raw["kind"])),
                x=float(raw.get("x", 0.0)),
                y=float(raw.get("y", 0.0)),
                interfaces=[
                    Interface(
                        name=str(item["name"]),
                        vlan_id=item.get("vlan_id"),
                        ip=item.get("ip"),
                        peer_device_id=item.get("peer_device_id"),
                        peer_interface=item.get("peer_interface"),
                    )
                    for item in raw.get("interfaces", [])
                ],
            )
            topology.devices.append(device)
            max_id = max(max_id, device.id)
        # Nettoie les références de lien vers des équipements absents.
        known = {d.id for d in topology.devices}
        for device in topology.devices:
            for iface in device.interfaces:
                peer = topology.device(iface.peer_device_id) if iface.linked else None
                if iface.linked and (
                    iface.peer_device_id not in known
                    or peer is None
                    or peer.interface(iface.peer_interface) is None
                ):
                    iface.peer_device_id = None
                    iface.peer_interface = None
        topology._next_id = max(int(data.get("next_id", 0)), max_id + 1)
        return topology
