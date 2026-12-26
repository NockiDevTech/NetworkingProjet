"""Moteur de routage : routes connectées, vérification, joignabilité.

Les routes connectées sont déduites des interfaces IP des routeurs de la
topologie. Les routes statiques et la route par défaut viennent du
``RoutingData`` saisi par l'utilisateur. La joignabilité d'un réseau
depuis un routeur se résout récursivement via les sauts suivants.
"""

from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface, IPv4Network

from models.routing import RoutingData, StaticRoute
from models.topology import Device, DeviceKind, Topology


@dataclass(frozen=True)
class RouteEntry:
    """Ligne d'une table de routage affichée pour un routeur."""

    kind: str  # "Connectée", "Statique" ou "Par défaut"
    destination: IPv4Network
    next_hop: str | None
    out_interface: str | None
    status: str
    level: str  # "ok", "warn" ou "error"
    route_index: int | None = None  # index dans RoutingData (routes saisies)


def routers_of(topology: Topology) -> list[Device]:
    """Routeurs de la topologie, dans l'ordre du schéma."""
    return [d for d in topology.devices if d.kind is DeviceKind.ROUTER]


def connected_networks(router: Device) -> list[tuple[IPv4Network, str]]:
    """Réseaux connectés d'un routeur : (réseau, interface), sans doublon."""
    result: list[tuple[IPv4Network, str]] = []
    seen: set[IPv4Network] = set()
    for iface in router.interfaces:
        if iface.ip:
            network = IPv4Interface(iface.ip).network
            if network not in seen:
                seen.add(network)
                result.append((network, iface.name))
    return result


def _interface_for(router: Device, ip: str) -> str | None:
    address = IPv4Address(ip)
    for network, iface_name in connected_networks(router):
        if address in network:
            return iface_name
    return None


def build_entries(
    topology: Topology, data: RoutingData, router: Device
) -> list[RouteEntry]:
    """Table de routage complète d'un routeur (connectées puis saisies)."""
    entries: list[RouteEntry] = []
    connected = connected_networks(router)
    for network, iface_name in connected:
        entries.append(
            RouteEntry("Connectée", network, None, iface_name, "OK", "ok")
        )

    seen_destinations: set[IPv4Network] = set()
    for index, route in enumerate(data.routes):
        if route.device_id != router.id:
            continue
        destination = route.network
        kind = "Par défaut" if route.is_default else "Statique"
        problems: list[str] = []
        level = "ok"
        out_iface = _interface_for(router, route.next_hop)
        if out_iface is None:
            problems.append("Saut suivant hors des réseaux connectés")
            level = "warn"
        if destination in seen_destinations:
            problems.append("Destination déjà présente")
            level = "error"
        seen_destinations.add(destination)
        if not route.is_default:
            for network, _name in connected:
                if destination.overlaps(network):
                    problems.append(
                        f"Recouvre le réseau connecté {network}"
                    )
                    if level == "ok":
                        level = "warn"
                    break
        status = "OK" if not problems else " · ".join(problems)
        entries.append(
            RouteEntry(
                kind, destination, route.next_hop, out_iface, status, level, index
            )
        )
    return entries


# -- joignabilité -------------------------------------------------------------------


def _ip_owners(topology: Topology) -> dict[IPv4Address, Device]:
    owners: dict[IPv4Address, Device] = {}
    for device in topology.devices:
        if device.kind is not DeviceKind.ROUTER:
            continue
        for iface in device.interfaces:
            if iface.ip:
                owners[IPv4Interface(iface.ip).ip] = device
    return owners


def _all_networks(topology: Topology) -> list[IPv4Network]:
    networks: list[IPv4Network] = []
    for router in routers_of(topology):
        for network, _name in connected_networks(router):
            if network not in networks:
                networks.append(network)
    return networks


def _resolve(
    router: Device,
    network: IPv4Network,
    topology: Topology,
    data: RoutingData,
    owners: dict[IPv4Address, Device],
    seen: frozenset[int],
) -> str | None:
    """Chemin libellé vers ``network`` depuis ``router``, ou None."""
    if network in {n for n, _ in connected_networks(router)}:
        return "Connectée"
    if router.id in seen:
        return None
    seen = seen | {router.id}

    candidates: list[StaticRoute] = []
    default: StaticRoute | None = None
    for route in data.routes_for(router.id):
        if route.is_default:
            default = route
        elif route.network == network:
            candidates.append(route)
    if default is not None:
        candidates.append(default)

    connected = [n for n, _ in connected_networks(router)]
    for route in candidates:
        kind = "Par défaut" if route.is_default else "Statique"
        owner = owners.get(IPv4Address(route.next_hop))
        if owner is not None and owner.id != router.id:
            if _resolve(owner, network, topology, data, owners, seen):
                return f"{kind} via {route.next_hop}"
        elif _interface_for(router, route.next_hop) is not None:
            # Saut suivant dans un réseau connecté mais équipement absent
            # du schéma (passerelle externe) : sortie supposée possible.
            return f"{kind} via {route.next_hop}"
    return None


def reachability(
    topology: Topology, data: RoutingData
) -> dict[int, dict[str, str]]:
    """Pour chaque routeur : statut de joignabilité de chaque réseau."""
    owners = _ip_owners(topology)
    networks = _all_networks(topology)
    result: dict[int, dict[str, str]] = {}
    for router in routers_of(topology):
        statuses: dict[str, str] = {}
        for network in networks:
            label = _resolve(router, network, topology, data, owners, frozenset())
            statuses[str(network)] = label or "Non joignable"
        result[router.id] = statuses
    return result
