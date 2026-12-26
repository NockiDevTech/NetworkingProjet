"""Génération de configuration Cisco IOS à partir d'un plan (Phase 5).

Produit des commandes prêtes à coller sur un routeur « router-on-a-stick »
(une sous-interface par sous-réseau), avec les pools DHCP des
départements qui en demandent. Le VLAN d'une sous-interface est celui
du département si le projet le fournit, sinon le numéro d'ordre.
"""

import re
import unicodedata

from models.plan import AddressPlan


def _pool_name(name: str, index: int) -> str:
    ascii_name = (
        unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    )
    cleaned = re.sub(r"[^A-Z0-9]+", "_", ascii_name.upper()).strip("_")
    return (cleaned or f"POOL_{index}")[:32]


def generate_cisco_config(
    plan: AddressPlan,
    vlans: dict[str, int] | None = None,
    dhcp_names: set[str] | None = None,
) -> str:
    """Retourne le script de configuration IOS correspondant au plan."""
    vlans = vlans or {}
    dhcp_names = dhcp_names or set()
    lines = [
        "! Configuration générée par IP Architect",
        f"! Réseau principal : {plan.parent} (méthode {plan.method})",
        "!",
        "interface GigabitEthernet0/0",
        " no shutdown",
        "!",
    ]
    for index, planned in enumerate(plan.subnets, start=1):
        subnet, details = planned.subnet, planned.details
        lines.append(f"! {subnet.name} — {subnet.network}")
        lines.append(f"interface GigabitEthernet0/0.{index}")
        lines.append(f" description {subnet.name}")
        lines.append(f" encapsulation dot1Q {vlans.get(subnet.name, index)}")
        if subnet.gateway is not None:
            lines.append(f" ip address {subnet.gateway} {details.netmask}")
        else:
            lines.append(" ! Aucune passerelle définie pour ce sous-réseau")
        lines.append(" no shutdown")
        lines.append("!")
        if subnet.name in dhcp_names:
            lines.append(f"ip dhcp pool {_pool_name(subnet.name, index)}")
            lines.append(
                f" network {details.network_address} {details.netmask}"
            )
            if subnet.gateway is not None:
                lines.append(f" default-router {subnet.gateway}")
                lines.append(
                    f"ip dhcp excluded-address {subnet.gateway} {subnet.gateway}"
                )
            lines.append("!")
    lines += ["end", "write memory"]
    return "\n".join(lines) + "\n"
