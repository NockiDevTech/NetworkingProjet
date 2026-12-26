"""Conseils d'optimisation d'un plan d'adressage (Phase 5).

Observations actionnables, jamais bloquantes : le plan reste utilisable,
ces conseils aident seulement à repérer les gaspillages évidents.
"""

from models.plan import AddressPlan


def _fr_percent(value: float) -> str:
    return f"{value:.1f} %".replace(".", ",")


def plan_advice(plan: AddressPlan) -> list[str]:
    """Retourne au plus six observations sur le plan donné."""
    advice: list[str] = []

    if plan.utilization < 50:
        host_bits = max(2, (plan.allocated_addresses - 1).bit_length())
        suggestion = f"{plan.parent.network_address}/{32 - host_bits}"
        advice.append(
            f"Utilisation faible ({_fr_percent(plan.utilization)}) : les "
            f"sous-réseaux occupent {plan.allocated_addresses} adresses — un "
            f"réseau principal en {suggestion} suffirait."
        )

    for planned in plan.subnets:
        requested = planned.requested_hosts
        usable = planned.details.usable_hosts
        if requested and usable >= max(4 * requested, requested + 50):
            advice.append(
                f"« {planned.subnet.name} » semble surdimensionné : {usable} "
                f"adresses utilisables pour {requested} équipements."
            )

    if len(plan.free_blocks) >= 3:
        advice.append(
            f"L'espace libre est fragmenté en {len(plan.free_blocks)} blocs "
            "CIDR ; il ne pourrait être réassemblé qu'en renumérotant."
        )

    if plan.subnets and all(s.subnet.gateway is None for s in plan.subnets):
        advice.append(
            "Aucune passerelle n'est définie : les sous-réseaux ne pourront "
            "pas communiquer entre eux sans routeur."
        )

    return advice[:6]
