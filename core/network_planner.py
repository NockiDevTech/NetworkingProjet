"""Network Planner : plan d'adressage global d'une entreprise (Phase 4).

Le projet (entreprise, bâtiments, départements) est traduit en
départements préfixés par leur bâtiment, puis délégué aux moteurs
VLSM ou FLSM existants — aucun algorithme n'est dupliqué ici.
"""

from dataclasses import replace

from core.flsm import flsm_for_departments
from core.validation import ValidationError
from core.vlsm import plan_vlsm
from models.department import Department
from models.plan import AddressPlan
from models.project import NetworkProject


def labelled_departments(project: NetworkProject) -> tuple[Department, ...]:
    """Départements préfixés par leur bâtiment (« Bâtiment A — Commercial »).

    Le préfixe rend les noms uniques même si deux bâtiments possèdent
    un département de même nom, et désigne le sous-réseau correspondant.
    Lève ``ValidationError`` si un département n'est rattaché à aucun
    bâtiment du projet.
    """
    canonical = {building.name.casefold(): building.name for building in project.buildings}
    labelled: list[Department] = []
    for department in project.departments:
        name = department.name.strip()
        if department.building is None:
            raise ValidationError(
                f"Le département « {name} » n'est rattaché à aucun bâtiment."
            )
        building = canonical.get(department.building.casefold())
        if building is None:
            raise ValidationError(
                f"Le département « {name} » référence un bâtiment inconnu : "
                f"« {department.building} »."
            )
        labelled.append(
            replace(department, name=f"{building} — {name}", building=building)
        )
    return tuple(labelled)


def generate_plan(project: NetworkProject) -> AddressPlan:
    """Génère le plan d'adressage complet du projet (VLSM ou FLSM)."""
    departments = labelled_departments(project)
    if project.method == "VLSM":
        return plan_vlsm(
            project.network,
            departments,
            project.strategy,
            count_gateway=project.count_gateway,
        )
    return flsm_for_departments(
        project.network,
        departments,
        project.strategy,
        count_gateway=project.count_gateway,
    )
