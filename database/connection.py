"""Connexion SQLite locale d'IP Architect (Phase 5, 100 % hors-ligne)."""

import sqlite3
import sys
from pathlib import Path

from database.migrations import init_schema

ROOT = Path(__file__).resolve().parent.parent


def default_db_path() -> Path:
    """Base locale par défaut.

    Développement : ``<racine du projet>/data/ip_architect.db``.
    Exécutable gelé (PyInstaller) : ``data/`` à côté de l'exécutable,
    pour rester inscriptible où que l'utilisateur dézippe le programme.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "data" / "ip_architect.db"
    return ROOT / "data" / "ip_architect.db"


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    """Ouvre la base (la crée et l'initialise au besoin) et l'équiper."""
    db_path = Path(path) if path is not None else default_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    init_schema(conn)
    return conn
