"""Découpage FLSM : des sous-réseaux tous de la même taille."""

from collections.abc import Sequence
from ipaddress import IPv4Network

from core.subnetting import (
    MAX_LAN_PREFIX,
    build_subnet,
    make_plan,
    prefix_for_hosts,
    required_addresses,
)
from core.validation import (
    CapacityError,
    validate_departments,
    validate_positive_int,
)
from models.department import Department
from models.plan import AddressPlan, GatewayStrategy, PlannedSubnet
from models.subnet import Subnet

# Au-delà, le calcul figerait l'interface et le tableau serait illisible.
MAX_SUBNETS = 65_536


def flsm_by_count(
    parent: IPv4Network,
    count: int,
    strategy: GatewayStrategy = GatewayStrategy.FIRST,
) -> AddressPlan:
    """Crée au moins ``count`` sous-réseaux (arrondi à la puissance de 2)."""
    validate_positive_int(count, "Le nombre de sous-réseaux")
    prefix = parent.prefixlen + (count - 1).bit_length()
    if prefix > MAX_LAN_PREFIX:
        raise CapacityError(
            f"Impossible de créer {count} sous-réseaux dans {parent} "
            f"(préfixe maximal : /{MAX_LAN_PREFIX})."
        )
    return _split(parent, prefix, strategy, None)


def flsm_by_hosts(
    parent: IPv4Network,
    hosts: int,
    strategy: GatewayStrategy = GatewayStrategy.FIRST,
    count_gateway: bool = True,
) -> AddressPlan:
    """Crée des sous-réseaux pouvant chacun accueillir ``hosts`` équipements."""
    validate_positive_int(hosts, "Le nombre d'hôtes")
    prefix = prefix_for_hosts(required_addresses(hosts, strategy, count_gateway))
    if prefix < parent.prefixlen:
        raise CapacityError(
            f"{parent} est trop petit pour {hosts} équipements par sous-réseau."
        )
    return _split(parent, prefix, strategy, hosts)


def flsm_for_departments(
    parent: IPv4Network,
    departments: Sequence[Department],
    strategy: GatewayStrategy = GatewayStrategy.FIRST,
    count_gateway: bool = True,
) -> AddressPlan:
    """FLSM nommé : un bloc identique par département, dans l'ordre donné.

    La taille est celle du plus gros besoin ; si le réseau ne contient
    pas assez de blocs, le nombre de sous-réseaux est porté à la
    puissance de 2 supérieure — à condition qu'ils restent assez
    grands pour le plus gros besoin.
    """
    validate_departments(departments)
    biggest = max(d.host_count for d in departments)
    required = required_addresses(biggest, strategy, count_gateway)
    base = flsm_by_hosts(parent, biggest, strategy, count_gateway)
    if len(base.subnets) < len(departments):
        base = flsm_by_count(parent, len(departments), strategy)
        if base.subnets[0].details.usable_hosts < required:
            raise CapacityError(
                f"Impossible de créer {len(departments)} sous-réseaux FLSM "
                f"assez grands pour {biggest} équipements dans {parent}."
            )
    remapped = [
        PlannedSubnet(
            Subnet(department.name, item.subnet.network, item.subnet.gateway),
            item.details,
            department.host_count,
        )
        for department, item in zip(departments, base.subnets)
    ]
    return make_plan("FLSM", parent, remapped)


def _split(
    parent: IPv4Network,
    prefix: int,
    strategy: GatewayStrategy,
    hosts: int | None,
) -> AddressPlan:
    """Découpe ``parent`` en blocs de préfixe ``prefix``."""
    total = 2 ** (prefix - parent.prefixlen)
    if total > MAX_SUBNETS:
        raise CapacityError(
            f"Ce découpage produirait {total} sous-réseaux "
            f"(limite : {MAX_SUBNETS}). Choisissez un réseau principal plus petit."
        )
    subnets = [
        build_subnet(f"Sous-réseau {index}", network, strategy, hosts)
        for index, network in enumerate(parent.subnets(new_prefix=prefix), start=1)
    ]
    return make_plan("FLSM", parent, subnets)
