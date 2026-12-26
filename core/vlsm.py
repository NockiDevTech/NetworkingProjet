"""Découpage VLSM : un bloc de taille adaptée à chaque besoin."""

from collections.abc import Sequence
from ipaddress import IPv4Network

from core.subnetting import (
    build_subnet,
    make_plan,
    prefix_for_hosts,
    required_addresses,
)
from core.validation import CapacityError, validate_departments
from models.department import Department
from models.plan import AddressPlan, GatewayStrategy


def plan_vlsm(
    parent: IPv4Network,
    departments: Sequence[Department],
    strategy: GatewayStrategy = GatewayStrategy.FIRST,
    count_gateway: bool = True,
) -> AddressPlan:
    """Attribue les sous-réseaux, du plus grand besoin au plus petit.

    Lève ``CapacityError`` si tout ne tient pas dans ``parent``.
    """
    validate_departments(departments)

    # sorted() est stable : à besoin égal, l'ordre de saisie est conservé.
    ordered = sorted(departments, key=lambda d: d.host_count, reverse=True)
    prefixes = [
        prefix_for_hosts(required_addresses(d.host_count, strategy, count_gateway))
        for d in ordered
    ]

    total = sum(2 ** (32 - prefix) for prefix in prefixes)
    if total > parent.num_addresses:
        raise CapacityError(
            f"Capacité insuffisante : {total} adresses nécessaires, "
            f"{parent.num_addresses} disponibles dans {parent}."
        )

    # Les tailles sont des puissances de 2 décroissantes : en les plaçant à la
    # suite, chaque bloc tombe toujours sur une frontière valide.
    cursor = int(parent.network_address)
    subnets = []
    for department, prefix in zip(ordered, prefixes):
        network = IPv4Network((cursor, prefix))
        subnets.append(
            build_subnet(department.name, network, strategy, department.host_count)
        )
        cursor += network.num_addresses

    return make_plan("VLSM", parent, subnets)
