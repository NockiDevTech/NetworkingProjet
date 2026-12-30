"""Explication pas à pas des calculs du moteur (mode apprentissage).

Ces fonctions reconstruisent le raisonnement à partir des résultats
réels (``IPv4Details``, ``IPv6Details``, ``AddressPlan``) : elles ne
recalculent rien d'autre que ce que le moteur a déjà fait, et servent
à apprendre le calcul manuel — bits, puissances de 2, opérations
binaires, alignement des blocs.
"""

from ipaddress import IPv4Address, IPv6Address

from core.ipv4 import to_binary
from core.subnetting import prefix_for_hosts, required_addresses
from models.network import IPv4Details, IPv6Details
from models.plan import AddressPlan, GatewayStrategy


def _fr_int(value: int) -> str:
    """Entier avec séparateurs de milliers (espaces)."""
    return f"{value:,}".replace(",", " ")


def _fr_percent(value: float) -> str:
    return f"{value:.1f} %".replace(".", ",")


def _octets(address: IPv4Address) -> list[int]:
    return list(address.packed)


def _bits_needed(required: int) -> tuple[int, str]:
    """Bits hôtes minimaux pour ``required`` adresses utilisables.

    Retourne (n, justification) en suivant la règle du moteur :
    le plus petit n tel que 2^n − 2 ≥ required (avec n ≥ 2).
    """
    prefix = prefix_for_hosts(required)
    n = 32 - prefix
    if n <= 2:
        return n, "minimum d'un réseau local : 2 bits hôtes"
    smaller = 2 ** (n - 1)
    just = (
        f"2^{n - 1} = {smaller} → {smaller - 2} utilisables, insuffisant ; "
        f"2^{n} = {2 ** n} → {2 ** n - 2} utilisables ✓"
    )
    return n, just


def _strategy_word(strategy: GatewayStrategy) -> str:
    if strategy is GatewayStrategy.FIRST:
        return "première adresse utilisable"
    if strategy is GatewayStrategy.LAST:
        return "dernière adresse utilisable"
    return "aucune passerelle"


def _need_line(hosts: int, strategy: GatewayStrategy, count_gateway: bool) -> str:
    """Justification du nombre d'adresses utilisables nécessaires."""
    required = required_addresses(hosts, strategy, count_gateway)
    if strategy is GatewayStrategy.NONE:
        detail = "aucune passerelle (stratégie) : rien à ajouter"
    elif count_gateway:
        detail = f"{hosts} équipements + 1 passerelle"
    else:
        detail = f"{hosts} équipements (passerelle comptée dedans)"
    return f"Besoin : {detail} = {required} adresses utilisables"


def _gateway_text(planned, strategy: GatewayStrategy) -> str:
    gateway = planned.subnet.gateway
    if gateway is None:
        return "passerelle : aucune"
    return f"passerelle {gateway} ({_strategy_word(strategy)})"


# -- Calculateur IPv4 ----------------------------------------------------------


def explain_ipv4(details: IPv4Details) -> str:
    """Étapes du calcul IPv4, de la saisie au résultat."""
    prefix = details.prefix
    host_bits = 32 - prefix
    total = details.total_addresses
    lines = [f"Analyse de {details.address}/{prefix}", ""]

    lines.append("1. Découpage du préfixe")
    if details.prefix_assumed:
        lines.append(
            f"   Aucun préfixe saisi : /{prefix} déduit de la classe "
            f"{details.address_class} (A = /8, B = /16, C = /24)."
        )
    lines.append(
        f"   {prefix} bits pour le réseau, 32 − {prefix} = "
        f"{host_bits} bits pour les hôtes."
    )
    lines.append("")

    lines.append("2. Nombre d'adresses du bloc")
    lines.append(f"   2^{host_bits} = {_fr_int(total)} adresses au total.")
    lines.append("")

    lines.append("3. Masque de sous-réseau en binaire")
    ones = "1" * prefix + "0" * host_bits
    lines.append(f"   /{prefix} = {prefix} fois « 1 » puis « 0 » :")
    lines.append(f"   {details.netmask_binary} = {details.netmask}")
    lines.append("")

    lines.append("4. Adresse IP en binaire")
    lines.append(f"   {to_binary(details.address)}")
    lines.append("")

    lines.append("5. Adresse réseau = IP ET masque (bit à bit)")
    ip_bin = to_binary(details.address)
    mask_bin = details.netmask_binary
    net_bin = to_binary(details.network_address)
    lines.append(f"   {ip_bin}   (adresse)")
    lines.append(f"   {mask_bin}   (masque)")
    lines.append(f"   {'-' * len(net_bin)}")
    lines.append(f"   {net_bin}   (réseau)")
    octet_ops = " ; ".join(
        f"{a} ET {m} = {r}"
        for a, m, r in zip(
            _octets(details.address),
            _octets(details.netmask),
            _octets(details.network_address),
        )
    )
    lines.append(f"   Octet par octet : {octet_ops}.")
    lines.append("")

    if prefix <= 30:
        lines.append("6. Adresse de diffusion = réseau OU masque inversé")
        wildcard = IPv4Address((~int(details.netmask)) & 0xFFFFFFFF)
        lines.append(f"   Masque inversé (wildcard) : {to_binary(wildcard)} = {wildcard}")
        lines.append(f"   {net_bin}   (réseau)")
        lines.append(f"   {to_binary(wildcard)}   (wildcard)")
        lines.append(f"   {'-' * len(net_bin)}")
        lines.append(f"   {to_binary(details.broadcast)}   (diffusion)")
        lines.append("")
        lines.append("7. Adresses utilisables")
        lines.append(
            f"   {_fr_int(total)} − 2 (adresse réseau et adresse de "
            f"diffusion) = {details.usable_hosts} utilisables."
        )
    elif prefix == 31:
        lines.append("6. Cas particulier du /31")
        lines.append(
            "   Liaison point à point (RFC 3021) : pas d'adresse de "
            "diffusion, les 2 adresses sont utilisables."
        )
        lines.append("")
        lines.append("7. Adresses utilisables")
        lines.append(f"   Les {total} adresses du bloc sont utilisables.")
    else:
        lines.append("6. Cas particulier du /32")
        lines.append("   Hôte unique : la seule adresse est utilisable.")
        lines.append("")
        lines.append("7. Adresses utilisables")
        lines.append(f"   {_fr_int(total)} adresse utilisable (elle-même).")

    if prefix <= 30:
        lines.append(f"   Première : réseau + 1 = {details.first_usable}")
        lines.append(f"   Dernière : diffusion − 1 = {details.last_usable}")
    else:
        lines.append(
            f"   De {details.first_usable} à {details.last_usable}."
        )
    lines.append("")
    lines.append("8. Classe et type")
    lines.append(
        f"   Classe {details.address_class} — {details.address_type.value}."
    )
    return "\n".join(lines)


# -- Calculateur IPv6 ----------------------------------------------------------


def explain_ipv6(details: IPv6Details) -> str:
    """Étapes du calcul IPv6 (groupes, préfixe, masquage)."""
    prefix = details.prefix
    host_bits = 128 - prefix
    lines = [f"Analyse de {details.address}/{prefix}", ""]

    lines.append("1. Les 8 groupes de 16 bits")
    lines.append(f"   Forme développée : {details.expanded}")
    lines.append(f"   Forme canonique : {details.canonical}")
    if "::" in details.canonical:
        lines.append(
            "   « :: » compresse la plus longue suite de groupes nuls "
            "(à égalité, la première)."
        )
    lines.append("")

    lines.append("2. Préfixe et nombre d'adresses")
    if details.prefix_assumed:
        lines.append(
            "   Aucun préfixe saisi : /128 (hôte unique) par défaut."
        )
    lines.append(
        f"   {prefix} bits de réseau, 128 − {prefix} = "
        f"{host_bits} bits d'interface."
    )
    lines.append(
        f"   Nombre d'adresses : 2^{host_bits} = "
        f"{_fr_int(details.total_addresses)}."
    )
    lines.append("")

    lines.append("3. Adresse réseau (bits après le préfixe à zéro)")
    boundary = prefix % 16
    if boundary:
        index = prefix // 16
        groups = details.expanded.split(":")
        net_expanded = IPv6Address(details.network_address).exploded.split(":")
        kept = "1" * boundary + "0" * (16 - boundary)
        lines.append(
            f"   Groupe {index + 1} : {int(groups[index], 16):016b} ET "
            f"{kept} = {int(net_expanded[index], 16):016b}"
        )
    lines.append(
        f"   Les {prefix} premiers bits sont conservés, les autres "
        "passent à 0 :"
    )
    lines.append(f"   Réseau : {details.network_address} (/{prefix})")
    lines.append("")

    lines.append("4. Étendue du bloc")
    lines.append(f"   Première adresse : {details.first_address}")
    lines.append(f"   Dernière adresse : {details.last_address}")
    lines.append("")
    lines.append("5. Type d'adresse")
    lines.append(f"   {details.address_type.value}.")
    return "\n".join(lines)


# -- Subnetting FLSM -----------------------------------------------------------


def _enumeration_lines(plan: AddressPlan, strategy: GatewayStrategy) -> list[str]:
    lines: list[str] = []
    subnets = plan.subnets
    shown = subnets if len(subnets) <= 12 else [*subnets[:3], None, *subnets[-2:]]
    for planned in shown:
        if planned is None:
            lines.append("   …")
            continue
        lines.append(
            f"   {planned.subnet.name} : {planned.subnet.network} · "
            f"{_gateway_text(planned, strategy)}"
        )
    return lines


def explain_flsm(
    plan: AddressPlan,
    *,
    mode: str,
    value: int,
    strategy: GatewayStrategy,
    count_gateway: bool,
) -> str:
    """Étapes d'un découpage FLSM (page Subnetting)."""
    parent = plan.parent
    lines = [f"Découpage FLSM de {parent}", ""]
    new_prefix = plan.subnets[0].details.prefix if plan.subnets else parent.prefixlen
    block_size = 2 ** (32 - new_prefix)

    if mode == "count":
        borrowed = (value - 1).bit_length()
        lines.append("1. Bits empruntés au parent")
        if borrowed == 0:
            lines.append(f"   2^0 = 1 ≥ {value} : aucun bit emprunté.")
        else:
            lines.append(
                f"   Il faut 2^b ≥ {value} sous-réseaux : "
                f"2^{borrowed - 1} = {2 ** (borrowed - 1)} < {value} ≤ "
                f"2^{borrowed} = {2 ** borrowed} → b = {borrowed} bits."
            )
        lines.append("")
        lines.append("2. Nouveau préfixe et taille des blocs")
        lines.append(
            f"   /{parent.prefixlen} + {borrowed} = /{new_prefix} → "
            f"bloc de 2^{32 - new_prefix} = {_fr_int(block_size)} adresses."
        )
    else:
        required = required_addresses(value, strategy, count_gateway)
        host_bits, justification = _bits_needed(required)
        lines.append("1. Taille d'un bloc")
        lines.append(f"   {_need_line(value, strategy, count_gateway)}")
        lines.append(f"   Bits hôtes : {justification} → n = {host_bits}.")
        lines.append("")
        lines.append("2. Nouveau préfixe et taille des blocs")
        lines.append(
            f"   Préfixe /{new_prefix} → bloc de "
            f"2^{32 - new_prefix} = {_fr_int(block_size)} adresses."
        )

    lines.append("")
    lines.append(
        f"3. Succession des blocs (pas de {_fr_int(block_size)} adresses)"
    )
    lines.extend(_enumeration_lines(plan, strategy))
    lines.append("")
    lines.append("4. Passerelle")
    lines.append(f"   Stratégie : {_strategy_word(strategy)}.")
    lines.append("")
    lines.append("Bilan")
    lines.append(
        f"   {_fr_int(plan.allocated_addresses)} / "
        f"{_fr_int(parent.num_addresses)} adresses allouées "
        f"({_fr_percent(plan.utilization)})."
    )
    return "\n".join(lines)


# -- Plans VLSM / FLSM nommés ----------------------------------------------------


def _subnet_block_lines(
    planned, strategy: GatewayStrategy, count_gateway: bool
) -> list[str]:
    details = planned.details
    hosts = planned.requested_hosts
    lines = []
    if hosts is not None:
        required = required_addresses(hosts, strategy, count_gateway)
        _, justification = _bits_needed(required)
        lines.append(f"   {_need_line(hosts, strategy, count_gateway)}")
        lines.append(
            f"   Bits hôtes : {justification} → préfixe /{details.prefix}."
        )
    lines.append(
        f"   Bloc de {details.total_addresses} adresses → "
        f"{planned.subnet.network} · {_gateway_text(planned, strategy)}"
    )
    lines.append(
        f"   Utilisables : {details.first_usable} – {details.last_usable} "
        f"({details.usable_hosts})"
    )
    return lines


def _plan_bilan(plan: AddressPlan) -> list[str]:
    free = ", ".join(str(block) for block in plan.free_blocks) or "aucun"
    return [
        "",
        "Bilan",
        f"   Allouées : {_fr_int(plan.allocated_addresses)} / "
        f"{_fr_int(plan.parent.num_addresses)} "
        f"({_fr_percent(plan.utilization)} du bloc).",
        f"   Espace libre : {free}.",
    ]


def explain_plan(
    plan: AddressPlan, *, strategy: GatewayStrategy, count_gateway: bool
) -> str:
    """Étapes d'un plan VLSM ou FLSM nommé (VLSM Planner, Network Planner)."""
    parent = plan.parent
    if plan.method == "FLSM":
        return _explain_flsm_named(plan, strategy, count_gateway)

    lines = [f"Plan VLSM de {parent}", ""]
    order = " → ".join(
        f"{p.subnet.name} ({p.requested_hosts})" for p in plan.subnets
    )
    lines.append("1. Ordre de traitement")
    lines.append(f"   Du plus grand au plus petit besoin : {order}.")
    lines.append("   (Les gros blocs d'abord restent toujours alignés.)")
    lines.append("")

    step = 2
    for planned in plan.subnets:
        hosts = planned.requested_hosts
        lines.append(f"{step}. {planned.subnet.name} — {hosts} équipements")
        lines.extend(_subnet_block_lines(planned, strategy, count_gateway))
        following = int(planned.subnet.network.network_address) + (
            planned.subnet.network.num_addresses
        )
        if following <= int(parent.broadcast_address):
            lines.append(f"   Prochain bloc libre : {IPv4Address(following)}")
        else:
            lines.append("   Prochain bloc libre : fin du réseau principal.")
        lines.append("")
        step += 1

    lines.extend(_plan_bilan(plan))
    return "\n".join(lines)


def _explain_flsm_named(
    plan: AddressPlan, strategy: GatewayStrategy, count_gateway: bool
) -> list[str]:
    parent = plan.parent
    biggest = max(plan.subnets, key=lambda p: p.requested_hosts or 0)
    hosts = biggest.requested_hosts or 0
    required = required_addresses(hosts, strategy, count_gateway)
    min_prefix = prefix_for_hosts(required)
    final_prefix = plan.subnets[0].details.prefix
    block_size = 2 ** (32 - final_prefix)

    lines = [f"Plan FLSM de {parent} (blocs identiques)", ""]
    lines.append("1. Taille imposée par le plus gros besoin")
    lines.append(f"   « {biggest.subnet.name} » : {hosts} équipements.")
    lines.append(f"   {_need_line(hosts, strategy, count_gateway)}")
    _, justification = _bits_needed(required)
    lines.append(f"   Bits hôtes : {justification} → bloc minimal /{min_prefix}.")
    lines.append("")

    available = 2 ** (min_prefix - parent.prefixlen) if min_prefix >= parent.prefixlen else 0
    lines.append("2. Nombre de blocs")
    if final_prefix == min_prefix:
        lines.append(
            f"   Blocs de /{min_prefix} dans {parent} : {available} → "
            f"suffisant pour {len(plan.subnets)} départements."
        )
    else:
        borrowed = final_prefix - parent.prefixlen
        lines.append(
            f"   Blocs de /{min_prefix} dans {parent} : {available} seulement "
            f"— insuffisant pour {len(plan.subnets)} départements."
        )
        lines.append(
            f"   On emprunte {borrowed} bits au parent (2^{borrowed} = "
            f"{2 ** borrowed} ≥ {len(plan.subnets)}) → préfixe "
            f"/{final_prefix}, bloc de {_fr_int(block_size)} adresses "
            f"({plan.subnets[0].details.usable_hosts} utilisables ≥ "
            f"{required} ✓)."
        )
    lines.append("")

    lines.append(
        f"3. Attribution (un bloc de {_fr_int(block_size)} adresses par département)"
    )
    for planned in plan.subnets:
        lines.append(f"   {planned.subnet.name} : {planned.subnet.network}")
    lines.append("")
    lines.append("4. Passerelle")
    lines.append(f"   Stratégie : {_strategy_word(strategy)}.")
    lines.extend(_plan_bilan(plan))
    return "\n".join(lines)
