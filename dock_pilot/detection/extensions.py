"""PHP extension inference (read-only, zero-hallucination).

Only explicit ``ext-*`` requirements are installed:
  * composer.json ``require`` / ``require-dev``
  * ``require`` blocks in composer.lock packages
  * laravel/framework's own upstream requirements (or its locked require block)
  * the explicitly selected database driver

Package names are never used to guess extensions. A package that *suggests* an
extension is not a reason to install it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..knowledge.matrix import (
    DB_DRIVER_MAP,
    LARAVEL_CORE_EXTENSIONS_BY_MAJOR,
)
from .project import ProjectInfo

# Bundled into PHP 8.0+ and cannot/should not be installed separately.
_BUNDLED_EXTENSIONS = {"json", "pcre", "standard", "core"}


@dataclass
class ExtensionResult:
    extensions: list[str]
    reasons: dict[str, str] = field(default_factory=dict)  # ext -> human-readable why
    notes: list[str] = field(default_factory=list)


def _add(exts: dict[str, str], name: str, reason: str) -> None:
    ext = name.strip().lower()
    if not ext or ext in _BUNDLED_EXTENSIONS:
        return
    if ext not in exts:
        exts[ext] = reason


def _explicit_lock_requirements(info: ProjectInfo) -> dict[str, str]:
    """Return ext -> reason from every locked package's require block."""
    found: dict[str, str] = {}
    for pkg in info.locked_packages + info.locked_packages_dev:
        name = str(pkg.get("name") or "?")
        require = pkg.get("require", {}) or {}
        if not isinstance(require, dict):
            continue
        for requirement in require:
            if isinstance(requirement, str) and requirement.startswith("ext-"):
                _add(found, requirement[4:], f"Explicitly required by locked package {name} ({requirement}).")
    return found


def _laravel_core_requirements(info: ProjectInfo) -> dict[str, str]:
    """Return ext -> reason from laravel/framework only, not from guesses."""
    found: dict[str, str] = {}
    framework = next((p for p in info.locked_packages if p.get("name") == "laravel/framework"), None)
    if framework:
        require = framework.get("require", {}) or {}
        version = str(framework.get("version") or "locked version")
        if isinstance(require, dict):
            for requirement in require:
                if isinstance(requirement, str) and requirement.startswith("ext-"):
                    _add(found, requirement[4:], f"Explicitly required by laravel/framework {version} ({requirement}).")
        if found:
            return found

    major = info.laravel_major
    if major in LARAVEL_CORE_EXTENSIONS_BY_MAJOR:
        for ext in LARAVEL_CORE_EXTENSIONS_BY_MAJOR[major]:
            _add(
                found,
                ext,
                f"Explicitly required by Laravel {major}.x core composer.json (ext-{ext}); "
                "no composer.lock framework requirement was available.",
            )
    return found


def detect_extensions(info: ProjectInfo, db_driver: str | None = None) -> ExtensionResult:
    exts: dict[str, str] = {}

    # 1. Explicit composer.json requirements.
    for name in info.packages + info.packages_dev:
        if isinstance(name, str) and name.startswith("ext-"):
            _add(exts, name[4:], f"Explicitly required by composer.json ({name}).")

    # 2. Explicit requirements in the resolved dependency graph.
    for ext, reason in _explicit_lock_requirements(info).items():
        _add(exts, ext, reason)

    # 3. laravel/framework's own requirements (locked, else upstream per-major).
    for ext, reason in _laravel_core_requirements(info).items():
        _add(exts, ext, reason)

    # 4. Explicitly selected database driver.
    driver = (db_driver or "").lower()
    if driver in DB_DRIVER_MAP:
        meta = DB_DRIVER_MAP[driver]
        _add(exts, meta["ext"], f"Required by the selected {driver} database driver ({meta['service']}).")
        _add(exts, "pdo", f"PDO is required to use the selected {driver} database driver.")
        if driver == "sqlsrv":
            _add(exts, "sqlsrv", "Required by the selected SQL Server database driver.")

    notes: list[str] = []
    if "imagick" in exts:
        notes.append("imagick requires libmagickwand-dev and pecl installation; the build may be slower.")
    if {"pdo_sqlsrv", "sqlsrv"} & set(exts):
        notes.append("SQL Server extensions require Microsoft ODBC drivers and are best supported on Debian/Ubuntu-based images (not Alpine).")

    final = sorted(exts)
    return ExtensionResult(extensions=final, reasons={k: exts[k] for k in final}, notes=notes)
