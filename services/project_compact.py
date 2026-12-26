"""Format compact de projet partageable (.ipa) : JSON compressé.

Un fichier ``.ipa`` (IP Architect Archive) contient, en JSON minimifié
puis compressé gzip, tout ce qui constitue un projet : le plan du
Network Planner, le schéma du Concepteur de topologie et les routes du
Planificateur de routage. Il se partage tel quel (messagerie, clé USB…)
puis s'importe dans l'application en un seul fichier.
"""

import gzip
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from models.project import NetworkProject
from models.routing import RoutingData
from models.topology import Topology
from services.project_json import FORMAT as JSON_FORMAT
from services.project_json import VERSION as JSON_VERSION
from services.project_json import project_from_dict, project_to_dict

FORMAT = "ip-architect-compact"
VERSION = 1
EXTENSION = ".ipa"


@dataclass(frozen=True)
class CompactBundle:
    """Contenu décompressé d'un fichier .ipa."""

    project: NetworkProject
    topology: Topology | None
    routing: RoutingData | None


def build_payload(
    project: NetworkProject,
    topology: Topology | None = None,
    routing: RoutingData | None = None,
) -> dict:
    """Assemble le dictionnaire complet d'un projet partageable."""
    project_data = project_to_dict(project)
    project_data.pop("format", None)
    project_data.pop("version", None)
    return {
        "format": FORMAT,
        "version": VERSION,
        "app": "IP Architect",
        "exported_at": datetime.now().isoformat(timespec="seconds"),
        "project": project_data,
        "topology": topology.to_dict() if topology is not None else None,
        "routing": routing.to_dict() if routing is not None else None,
    }


def payload_from_dict(data: dict) -> CompactBundle:
    """Reconstruit (et valide) un projet complet depuis son dictionnaire."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(
            "Fichier inconnu : un projet compact IP Architect (.ipa) est attendu."
        )
    if int(data.get("version", 0)) != VERSION:
        raise ValueError(
            f"Version .ipa non prise en charge : {data.get('version')!r} "
            f"(version {VERSION} attendue)."
        )
    raw_project = data.get("project")
    if not isinstance(raw_project, dict):
        raise ValueError("Section projet absente ou invalide dans le fichier .ipa.")
    project_data = {
        "format": JSON_FORMAT,
        "version": JSON_VERSION,
        **raw_project,
    }
    project = project_from_dict(project_data)
    topology = (
        Topology.from_dict(data["topology"]) if data.get("topology") else None
    )
    routing = RoutingData.from_dict(data.get("routing"))
    return CompactBundle(project=project, topology=topology, routing=routing)


def save_compact_project(
    project: NetworkProject,
    topology: Topology | None,
    routing: RoutingData | None,
    path: str | Path,
) -> Path:
    """Écrit le projet complet sous forme de fichier .ipa compressé."""
    payload = build_payload(project, topology, routing)
    raw = json.dumps(
        payload, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    target = Path(path)
    target.write_bytes(gzip.compress(raw, compresslevel=9))
    return target


def load_compact_project(path: str | Path) -> CompactBundle:
    """Lit un fichier .ipa (gzip) — un JSON clair est aussi accepté."""
    blob = Path(path).read_bytes()
    try:
        raw = gzip.decompress(blob)
    except (OSError, EOFError):
        raw = blob  # repli : JSON non compressé
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Fichier .ipa illisible : {error}") from error
    return payload_from_dict(data)
