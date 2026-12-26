"""Découpage FLSM : des sous-réseaux tous de la même taille."""

from ipaddress import IPv4Network

from core.subnetting import (
    MAX_LAN_PREFIX,
    build_subnet,
    make_plan,
    prefix_for_hosts,
    required_addresses,
)
from core.validation import CapacityError, validate_positive_int
from models.plan import AddressPlan, GatewayStrategy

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
