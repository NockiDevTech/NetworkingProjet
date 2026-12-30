"""Génération Cisco IOS depuis la topologie et le plan de routage.

Pour chaque routeur du schéma : ses interfaces IP (avec encapsulation
802.1Q en sous-interface lorsqu'un VLAN est associé), ses routes
statiques et sa route par défaut éventuelle.
"""

import re

from ipaddress import IPv4Interface

from core.routing import routers_of
from models.routing import RoutingData
from models.topology import Device, Topology


def _hostname(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9-]", "-", name).strip("-")
    return cleaned or "Routeur"


def router_config(
    topology: Topology, data: RoutingData, router: Device
) -> str:
    """Script IOS d'un seule routeur du schéma."""
    lines = [
        "! Configuration générée par IP Architect (concepteur de topologie)",
        f"hostname {_hostname(router.name)}",
        "!",
    ]
    for iface in router.interfaces:
        if not iface.ip:
            continue
        interface = IPv4Interface(iface.ip)
        if iface.vlan_id:
            lines.append(f"interface {iface.name}.{iface.vlan_id}")
            lines.append(f" encapsulation dot1Q {iface.vlan_id}")
        else:
            lines.append(f"interface {iface.name}")
        lines.append(
            f" ip address {interface.ip} {interface.network.netmask}"
        )
        lines.append(" no shutdown")
        lines.append("!")
    for route in data.routes_for(router.id):
        lines.append(
            f"ip route {route.network.network_address} "
            f"{route.network.netmask} {route.next_hop}"
        )
    if data.routes_for(router.id):
        lines.append("!")
    lines.append("end")
    return "\n".join(lines)


def all_configs(topology: Topology, data: RoutingData) -> str:
    """Scripts de tous les routeurs du schéma, séparés par des marques."""
    blocks = []
    for router in routers_of(topology):
        blocks.append(
            f"! ===== {_hostname(router.name)} =====\n"
            + router_config(topology, data, router)
        )
    return "\n!\n".join(blocks)
