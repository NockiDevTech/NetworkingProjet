"""Dépôt des projets réseau : persistance SQLite des projets (Phase 5)."""

import json
import sqlite3
from dataclasses import replace
from datetime import datetime, timezone
from ipaddress import IPv4Network

from models.department import Department
from models.plan import GatewayStrategy
from models.project import Building, HistoryEntry, NetworkProject, ProjectSummary


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ProjectRepository:
    """Accès aux projets, bâtiments, départements et à l'historique."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]

    def list_projects(self) -> list[ProjectSummary]:
        """Projets récents d'abord (tri par date de modification)."""
        rows = self._conn.execute(
            "SELECT id, name, network, method, updated_at FROM projects "
            "ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        return [ProjectSummary(**dict(row)) for row in rows]

    def get(self, project_id: int) -> NetworkProject | None:
        row = self._conn.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
        if row is None:
            return None
        buildings = tuple(
            Building(r["name"])
            for r in self._conn.execute(
                "SELECT name FROM buildings WHERE project_id = ? ORDER BY position",
                (project_id,),
            )
        )
        departments = tuple(
            Department(
                r["name"],
                r["host_count"],
                vlan_id=r["vlan_id"],
                dhcp=bool(r["dhcp"]),
                building=r["building_name"],
            )
            for r in self._conn.execute(
                "SELECT * FROM departments WHERE project_id = ? ORDER BY position",
                (project_id,),
            )
        )
        return NetworkProject(
            name=row["name"],
            network=IPv4Network(row["network"]),
            buildings=buildings,
            departments=departments,
            method=row["method"],
            strategy=GatewayStrategy(row["strategy"]),
            count_gateway=bool(row["count_gateway"]),
        )

    def save(self, project: NetworkProject, project_id: int | None = None) -> int:
        """Insère ou met à jour le projet complet ; retourne son identifiant."""
        now = _now()
        with self._conn:
            if project_id is not None and self._exists(project_id):
                pid = project_id
                self._conn.execute(
                    "UPDATE projects SET name = ?, network = ?, method = ?, "
                    "strategy = ?, count_gateway = ?, updated_at = ? WHERE id = ?",
                    (
                        project.name,
                        str(project.network),
                        project.method,
                        project.strategy.value,
                        int(project.count_gateway),
                        now,
                        pid,
                    ),
                )
                self._conn.execute(
                    "DELETE FROM buildings WHERE project_id = ?", (pid,)
                )
                self._conn.execute(
                    "DELETE FROM departments WHERE project_id = ?", (pid,)
                )
            else:
                cursor = self._conn.execute(
                    "INSERT INTO projects(name, network, method, strategy, "
                    "count_gateway, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        project.name,
                        str(project.network),
                        project.method,
                        project.strategy.value,
                        int(project.count_gateway),
                        now,
                        now,
                    ),
                )
                pid = cursor.lastrowid
            for position, building in enumerate(project.buildings):
                self._conn.execute(
                    "INSERT INTO buildings(project_id, name, position) "
                    "VALUES (?, ?, ?)",
                    (pid, building.name, position),
                )
            for position, department in enumerate(project.departments):
                self._conn.execute(
                    "INSERT INTO departments(project_id, building_name, name, "
                    "host_count, vlan_id, dhcp, position) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (
                        pid,
                        department.building,
                        department.name,
                        department.host_count,
                        department.vlan_id,
                        int(department.dhcp),
                        position,
                    ),
                )
        return pid

    def delete(self, project_id: int) -> bool:
        with self._conn:
            cursor = self._conn.execute(
                "DELETE FROM projects WHERE id = ?", (project_id,)
            )
        return cursor.rowcount > 0

    def duplicate(self, project_id: int, new_name: str | None = None) -> int | None:
        """Copie un projet (« … (copie) » par défaut) ; retourne le nouvel id."""
        project = self.get(project_id)
        if project is None:
            return None
        name = new_name or f"{project.name} (copie)"
        return self.save(replace(project, name=name))

    def record_history(
        self, action: str, detail: str, project_id: int | None = None
    ) -> None:
        """Ajoute une entrée à l'historique (consultable dans les Rapports)."""
        with self._conn:
            self._conn.execute(
                "INSERT INTO history(project_id, action, detail, created_at) "
                "VALUES (?, ?, ?, ?)",
                (project_id, action, detail, _now()),
            )

    def history(
        self, project_id: int | None = None, limit: int = 50
    ) -> list[HistoryEntry]:
        if project_id is None:
            rows = self._conn.execute(
                "SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM history WHERE project_id = ? "
                "ORDER BY id DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        return [HistoryEntry(**dict(row)) for row in rows]

    # -- topologies (concepteur de schéma) -------------------------------------

    def load_topology(self, project_id: int | None) -> dict | None:
        """Données du schéma du projet (ou du schéma autonome si None)."""
        if project_id is None:
            row = self._conn.execute(
                "SELECT data FROM topologies WHERE project_id IS NULL"
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT data FROM topologies WHERE project_id = ?", (project_id,)
            ).fetchone()
        if row is None:
            return None
        return json.loads(row["data"])

    def save_topology(self, project_id: int | None, data: dict) -> None:
        """Enregistre (remplace) le schéma du projet ou le schéma autonome."""
        with self._conn:
            if project_id is None:
                self._conn.execute(
                    "DELETE FROM topologies WHERE project_id IS NULL"
                )
            else:
                self._conn.execute(
                    "DELETE FROM topologies WHERE project_id = ?", (project_id,)
                )
            self._conn.execute(
                "INSERT INTO topologies(project_id, data, updated_at) "
                "VALUES (?, ?, ?)",
                (project_id, json.dumps(data, ensure_ascii=False), _now()),
            )

    def adopt_topology(self, project_id: int) -> bool:
        """Rattache le schéma autonome au projet nouvellement créé."""
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE topologies SET project_id = ?, updated_at = ? "
                "WHERE project_id IS NULL",
                (project_id, _now()),
            )
        return cursor.rowcount > 0

    # -- routages (planificateur de routage) ------------------------------------

    def load_routing(self, project_id: int | None) -> dict | None:
        """Routes saisies du projet (ou autonomes si None)."""
        if project_id is None:
            row = self._conn.execute(
                "SELECT data FROM routings WHERE project_id IS NULL"
            ).fetchone()
        else:
            row = self._conn.execute(
                "SELECT data FROM routings WHERE project_id = ?", (project_id,)
            ).fetchone()
        if row is None:
            return None
        return json.loads(row["data"])

    def save_routing(self, project_id: int | None, data: dict) -> None:
        """Enregistre (remplace) les routes du projet ou autonomes."""
        with self._conn:
            if project_id is None:
                self._conn.execute(
                    "DELETE FROM routings WHERE project_id IS NULL"
                )
            else:
                self._conn.execute(
                    "DELETE FROM routings WHERE project_id = ?", (project_id,)
                )
            self._conn.execute(
                "INSERT INTO routings(project_id, data, updated_at) "
                "VALUES (?, ?, ?)",
                (project_id, json.dumps(data, ensure_ascii=False), _now()),
            )

    def adopt_routing(self, project_id: int) -> bool:
        """Rattache les routes autonomes au projet nouvellement créé."""
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE routings SET project_id = ?, updated_at = ? "
                "WHERE project_id IS NULL",
                (project_id, _now()),
            )
        return cursor.rowcount > 0

    def _exists(self, project_id: int) -> bool:
        return (
            self._conn.execute(
                "SELECT 1 FROM projects WHERE id = ?", (project_id,)
            ).fetchone()
            is not None
        )
