"""Fonctions communes aux découpages FLSM et VLSM."""

from collections.abc import Sequence
from ipaddress import IPv4Address, IPv4Network, summarize_address_range

from core.ipv4 import calculate
from models.plan import AddressPlan, GatewayStrategy, PlannedSubnet
from models.subnet import Subnet

# Un LAN a besoin d'au moins une adresse réseau, un broadcast et 2 hôtes.
MAX_LAN_PREFIX = 30


def required_addresses(
    hosts: int, strategy: GatewayStrategy, count_gateway: bool
) -> int:
    """Adresses utilisables nécessaires.

    Avec ``count_gateway``, la passerelle s'ajoute aux équipements. Sinon,
    le nombre saisi est censé l'inclure déjà.
    """
    extra = count_gateway and strategy is not GatewayStrategy.NONE
    return hosts + int(extra)


def prefix_for_hosts(usable: int) -> int:
    """Plus grand préfixe (plus petit bloc) offrant ``usable`` adresses.

    Le résultat est négatif si le besoin dépasse tout l'espace IPv4.
    """
    # 2**bits - 2 >= usable  <=>  2**bits > usable + 1
    host_bits = max(32 - MAX_LAN_PREFIX, (usable + 1).bit_length())
    return 32 - host_bits


def build_subnet(
    name: str,
    network: IPv4Network,
    strategy: GatewayStrategy,
    requested_hosts: int | None = None,
) -> PlannedSubnet:
    """Construit un sous-réseau et choisit sa passerelle."""
    details = calculate(network.network_address, network.prefixlen)
    gateway: IPv4Address | None = None
    if strategy is GatewayStrategy.FIRST:
        gateway = details.first_usable
    elif strategy is GatewayStrategy.LAST:
        gateway = details.last_usable
    return PlannedSubnet(Subnet(name, network, gateway), details, requested_hosts)


def check_no_overlap(parent: IPv4Network, networks: Sequence[IPv4Network]) -> None:
    """Vérifie que chaque bloc est dans ``parent`` et sans chevauchement."""
    ordered = sorted(networks)
    for network in ordered:
        if not network.subnet_of(parent):
            raise ValueError(f"{network} sort du réseau principal {parent}.")
    # Deux blocs CIDR sont disjoints ou imbriqués : après tri, comparer
    # les voisins suffit.
    for previous, current in zip(ordered, ordered[1:]):
        if previous.overlaps(current):
            raise ValueError(f"Chevauchement entre {previous} et {current}.")


def free_blocks(
    parent: IPv4Network, networks: Sequence[IPv4Network]
) -> tuple[IPv4Network, ...]:
    """Espace non attribué, exprimé en blocs CIDR."""
    blocks: list[IPv4Network] = []
    cursor = int(parent.network_address)
    for network in sorted(networks):
        start = int(network.network_address)
        if start > cursor:
            blocks += summarize_address_range(
                IPv4Address(cursor), IPv4Address(start - 1)
            )
        cursor = int(network.broadcast_address) + 1
    end = int(parent.broadcast_address)
    if cursor <= end:
        blocks += summarize_address_range(IPv4Address(cursor), IPv4Address(end))
    return tuple(blocks)


def make_plan(
    method: str, parent: IPv4Network, subnets: Sequence[PlannedSubnet]
) -> AddressPlan:
    """Vérifie le résultat puis assemble le plan d'adressage."""
    networks = [item.subnet.network for item in subnets]
    check_no_overlap(parent, networks)
    return AddressPlan(method, parent, tuple(subnets), free_blocks(parent, networks))
