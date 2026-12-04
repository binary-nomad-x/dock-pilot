"""PHP extension inference (read-only)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Set

from ..knowledge.matrix import BASE_EXTENSIONS, DB_DRIVER_MAP, PACKAGE_EXTENSION_MAP
from .project import ProjectInfo


@dataclass
class ExtensionResult:
    extensions: List[str]
    reasons: Dict[str, str] = field(default_factory=dict)  # ext -> reason
    notes: List[str] = field(default_factory=list)


def _add(exts: Dict[str, str], name: str, reason: str) -> None:
    name = name.strip().lower()
    if not name:
        return
    if name not in exts:
        exts[name] = reason
    # keep first reason (most direct) but could append; keep simple


def detect_extensions(info: ProjectInfo, db_driver: str | None = None) -> ExtensionResult:
    exts: Dict[str, str] = {}

    # Base
    for e in BASE_EXTENSIONS:
        _add(exts, e, "Required by Laravel core.")

    # DB driver
    driver = (db_driver or "").lower()
    if driver in DB_DRIVER_MAP:
        db_ext = DB_DRIVER_MAP[driver]["ext"]
        _add(exts, db_ext, f"Required for {driver} database driver ({DB_DRIVER_MAP[driver]['service']}).")
        if driver in ("mysql", "mariadb"):
            _add(exts, "pdo_mysql", f"Required for {driver} database driver.")
        elif driver in ("pgsql", "postgres", "postgresql"):
            _add(exts, "pdo_pgsql", "Required for PostgreSQL database driver.")
        elif driver == "sqlite":
            _add(exts, "pdo_sqlite", "Required for SQLite database driver.")
        elif driver == "sqlsrv":
            _add(exts, "pdo_sqlsrv", "Required for SQL Server database driver.")
            _add(exts, "sqlsrv", "Required for SQL Server database driver.")

    # ext-* from composer.json require/require-dev
    all_requires: Dict[str, str] = {}
    # composer.json
    # we only have package names in info; re-read not allowed here (detection reads disk? project.py did)
    # but this module is "detection" - it's fine to be pure given info; but we need ext-* keys.
    # info.packages contains keys like "ext-gd"? yes if present in require.
    for name in info.packages + info.packages_dev:
        if name.startswith("ext-"):
            ext = name[4:]
            _add(exts, ext, f"Explicitly required by composer.json ({name}).")

    # ext-* from composer.lock platform requirements
    for pkg in info.locked_packages + info.locked_packages_dev:
        req = pkg.get("require", {}) or {}
        for name in req.keys():
            if isinstance(name, str) and name.startswith("ext-"):
                ext = name[4:]
                _add(exts, ext, f"Required by locked package {pkg.get('name','?')} ({name}).")

    # Package heuristics (check both composer.json and lock names)
    known_names: Set[str] = {p.lower() for p in info.packages + info.packages_dev}
    for pkg in info.locked_packages + info.locked_packages_dev:
        n = pkg.get("name")
        if isinstance(n, str):
            known_names.add(n.lower())

    for needle, ext_list, reason in PACKAGE_EXTENSION_MAP:
        needle_l = needle.lower()
        matched = False
        if needle_l.startswith("ext-"):
            # handled above
            continue
        # exact or prefix match
        for name in known_names:
            if name == needle_l or name.startswith(needle_l):
                matched = True
                break
        if matched:
            for e in ext_list:
                _add(exts, e, reason)

    # Special case: if redis service will be used, ensure redis ext
    # (service detection happens separately; planner can add; but be helpful here)
    if "predis/predis" in known_names or "phpredis" in known_names:
        _add(exts, "redis", "Redis client package detected.")

    # imagick note
    notes: List[str] = []
    if "imagick" in exts:
        notes.append("imagick requires libmagickwand-dev and pecl install imagick; build may be slower.")
    if "pdo_sqlsrv" in exts or "sqlsrv" in exts:
        notes.append("SQL Server extensions (sqlsrv/pdo_sqlsrv) require Microsoft ODBC drivers and are best supported on Debian/Ubuntu-based images (not Alpine).")

    # Normalize / dedupe / sort
    # Remove 'pdo' duplicates side effects; keep pdo as base.
    # If pdo_mysql present, also no need for mysqli but harmless; keep if explicit.
    final = sorted(exts.keys())
    return ExtensionResult(extensions=final, reasons={k: exts[k] for k in final}, notes=notes)
