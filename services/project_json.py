"""Sérialisation JSON des projets réseau : export/import portable (Phase 5)."""

import json
from ipaddress import IPv4Network
from pathlib import Path

from models.department import Department
from models.plan import GatewayStrategy
from models.project import Building, NetworkProject

FORMAT = "ip-architect-project"
VERSION = 1


def project_to_dict(project: NetworkProject) -> dict:
    """Convertit un projet en dictionnaire sérialisable en JSON."""
    return {
        "format": FORMAT,
        "version": VERSION,
        "name": project.name,
        "network": str(project.network),
        "method": project.method,
        "strategy": project.strategy.value,
        "count_gateway": project.count_gateway,
        "buildings": [building.name for building in project.buildings],
        "departments": [
            {
                "name": department.name,
                "host_count": department.host_count,
                "vlan_id": department.vlan_id,
                "dhcp": department.dhcp,
                "building": department.building,
            }
            for department in project.departments
        ],
    }


def project_from_dict(data: dict) -> NetworkProject:
    """Reconstruit (et valide) un projet depuis sa forme JSON."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError("Fichier inconnu : un projet IP Architect JSON est attendu.")
    buildings = tuple(
        Building(str(name)) for name in data.get("buildings", [])
    )
    departments = tuple(
        Department(
            str(item.get("name", "")),
            int(item.get("host_count", 0)),
            vlan_id=item.get("vlan_id"),
            dhcp=bool(item.get("dhcp", False)),
            building=(
                str(item["building"]) if item.get("building") is not None else None
            ),
        )
        for item in data.get("departments", [])
    )
    return NetworkProject(
        name=str(data.get("name", "")),
        network=IPv4Network(str(data.get("network", ""))),
        buildings=buildings,
        departments=departments,
        method=str(data.get("method", "VLSM")),
        strategy=GatewayStrategy(
            str(data.get("strategy", GatewayStrategy.FIRST.value))
        ),
        count_gateway=bool(data.get("count_gateway", True)),
    )


def save_project_json(project: NetworkProject, path: str | Path) -> None:
    """Écrit le projet dans un fichier JSON."""
    text = json.dumps(project_to_dict(project), indent=2, ensure_ascii=False)
    Path(path).write_text(text, encoding="utf-8")


def load_project_json(path: str | Path) -> NetworkProject:
    """Lit un projet JSON et le valide via les modèles."""
    return project_from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
