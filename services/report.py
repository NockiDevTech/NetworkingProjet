"""Données communes aux exports d'un plan d'adressage (Phase 5)."""

from models.plan import AddressPlan

PLAN_HEADERS = [
    "Service",
    "Équipements",
    "Passerelle",
    "Sous-réseau attribué",
    "Masque",
    "Plage utilisable",
    "Adresses utilisables",
]


def plan_rows(plan: AddressPlan) -> list[dict[str, str]]:
    """Lignes du plan en dictionnaires prêts pour PDF, Excel et CSV."""
    rows: list[dict[str, str]] = []
    for planned in plan.subnets:
        subnet, details = planned.subnet, planned.details
        rows.append(
            {
                "Service": subnet.name,
                "Équipements": (
                    str(planned.requested_hosts)
                    if planned.requested_hosts is not None
                    else "—"
                ),
                "Passerelle": str(subnet.gateway) if subnet.gateway else "—",
                "Sous-réseau attribué": str(subnet.network),
                "Masque": str(details.netmask),
                "Plage utilisable": (
                    f"{details.first_usable} – {details.last_usable}"
                ),
                "Adresses utilisables": str(details.usable_hosts),
            }
        )
    return rows


def plan_title(plan: AddressPlan) -> str:
    return f"Plan d'adressage {plan.method} — {plan.parent}"


def summary_lines(plan: AddressPlan) -> list[tuple[str, str]]:
    """Paires (libellé, valeur) résumant le plan."""
    total_hosts = sum(p.requested_hosts or 0 for p in plan.subnets)
    percent = f"{plan.utilization:.1f} %".replace(".", ",")
    free = ", ".join(str(block) for block in plan.free_blocks) or "Aucun"
    return [
        ("Réseau principal", str(plan.parent)),
        ("Méthode", plan.method),
        ("Sous-réseaux", str(len(plan.subnets))),
        ("Équipements demandés", str(total_hosts)),
        (
            "Adresses allouées",
            f"{plan.allocated_addresses} / {plan.parent.num_addresses}",
        ),
        ("Utilisation du bloc", percent),
        ("Espace libre", free),
    ]
