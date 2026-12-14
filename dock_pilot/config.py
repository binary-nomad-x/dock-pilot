"""
Configuration model and env-file loader for Dock Pilot.

Supports `dockpilot.env` (canonical) and legacy `wizard.env` (deprecated).
"""
from __future__ import annotations

import os
import warnings
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv


class ConfigError(ValueError):
    """Invalid configuration."""


VALID_BASE_IMAGES = {"alpine", "bookworm", "debian", "ubuntu"}
VALID_RUNTIMES = {"fpm", "frankenphp", "octane"}
VALID_PROFILES = {"dev", "production"}
VALID_DB_DRIVERS = {"mysql", "mariadb", "pgsql", "postgres", "postgresql", "sqlite", "sqlsrv"}


@dataclass
class Config:
    """User-provided configuration (from CLI flags / env file / wizard answers)."""

    project_path: str = "."
    base_image: str = "alpine"  # alpine by default; planner overrides to bookworm when glibc is required
    php_version: str | None = None  # None => auto-detect
    runtime: str = "fpm"  # fpm|frankenphp|octane
    profile: str = "dev"  # dev|production
    db_driver: str | None = None
    db_name: str = "laravel"
    db_user: str = "laravel"
    db_password: str = "change-me"  # placeholder only; never a real secret
    db_port: str | None = None
    services: list[str] = field(default_factory=list)  # explicit service overrides/additions
    memory_budget_mb: int = 2048
    app_port: int = 8000
    node_version: str | None = None
    generate_makefile: bool = True
    generate_ci: bool = False
    force_eol: bool = False
    dry_run: bool = False
    no_interactive: bool = False

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.base_image not in VALID_BASE_IMAGES:
            errors.append(f"base_image must be one of {sorted(VALID_BASE_IMAGES)}")
        if self.runtime not in VALID_RUNTIMES:
            errors.append(f"runtime must be one of {sorted(VALID_RUNTIMES)}")
        if self.profile not in VALID_PROFILES:
            errors.append(f"profile must be one of {sorted(VALID_PROFILES)}")
        if self.memory_budget_mb < 256:
            errors.append("memory_budget_mb must be >= 256")
        if self.db_driver and self.db_driver.lower() not in VALID_DB_DRIVERS:
            errors.append(f"db_driver must be one of {sorted(VALID_DB_DRIVERS)}")
        if self.php_version:
            # basic sanity; full validation happens in planner
            from .knowledge.matrix import normalize_php_version
            if not normalize_php_version(self.php_version):
                errors.append(f"php_version '{self.php_version}' is not a recognizable PHP version")
        return errors

    def assert_valid(self) -> None:
        errs = self.validate()
        if errs:
            raise ConfigError("; ".join(errs))

    @property
    def is_production(self) -> bool:
        return self.profile == "production"


def _parse_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "y", "on")


def _parse_int(value: str | None, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except ValueError:
        return default


def find_config_file(project_path: str, explicit: str | None = None) -> str | None:
    """Find dockpilot.env (canonical) or legacy wizard.env. Returns path or None."""
    if explicit:
        p = explicit if os.path.isabs(explicit) else os.path.join(project_path, explicit)
        return p if os.path.exists(p) else None

    canonical = os.path.join(project_path, "dockpilot.env")
    if os.path.exists(canonical):
        return canonical

    legacy = os.path.join(project_path, "wizard.env")
    if os.path.exists(legacy):
        warnings.warn(
            "Using legacy 'wizard.env'. Rename it to 'dockpilot.env' (deprecated name will be removed in a future release).",
            DeprecationWarning,
            stacklevel=2,
        )
        return legacy
    return None


def load_config_from_env(project_path: str, env_path: str | None = None) -> Config:
    """Load config from an env file. Returns defaults if no file found."""
    cfg = Config(project_path=project_path)
    path = find_config_file(project_path, env_path)
    if not path:
        return cfg

    load_dotenv(path, override=True)

    # New canonical keys (DOCKPILOT_*) with fallback to legacy (DOCKER_*)
    def g(*keys: str) -> str | None:
        for k in keys:
            v = os.getenv(k)
            if v is not None and v != "":
                return v
        return None

    cfg.base_image = g("DOCKPILOT_BASE_IMAGE", "DOCKER_BASE_IMAGE") or cfg.base_image
    cfg.php_version = g("DOCKPILOT_PHP_VERSION", "DOCKER_PHP_VERSION") or cfg.php_version
    cfg.runtime = g("DOCKPILOT_RUNTIME") or cfg.runtime
    cfg.profile = g("DOCKPILOT_PROFILE") or ("production" if _parse_bool(g("DOCKER_PRODUCTION_MODE"), False) else cfg.profile)
    cfg.db_driver = g("DOCKPILOT_DB_DRIVER", "DOCKER_DB_DRIVER") or cfg.db_driver
    cfg.db_name = g("DOCKPILOT_DB_NAME", "DOCKER_DB_NAME") or cfg.db_name
    cfg.db_user = g("DOCKPILOT_DB_USER", "DOCKER_DB_USER") or cfg.db_user
    cfg.db_password = g("DOCKPILOT_DB_PASSWORD", "DOCKER_DB_PASSWORD") or cfg.db_password
    cfg.db_port = g("DOCKPILOT_DB_PORT", "DOCKER_DB_PORT") or cfg.db_port
    cfg.node_version = g("DOCKPILOT_NODE_VERSION") or cfg.node_version
    cfg.memory_budget_mb = _parse_int(g("DOCKPILOT_MEMORY_BUDGET_MB"), cfg.memory_budget_mb)
    cfg.app_port = _parse_int(g("DOCKPILOT_APP_PORT"), cfg.app_port)
    cfg.generate_makefile = _parse_bool(g("DOCKPILOT_GENERATE_MAKEFILE", "DOCKER_GENERATE_MAKEFILE"), cfg.generate_makefile)
    cfg.generate_ci = _parse_bool(g("DOCKPILOT_GENERATE_CI", "DOCKER_GENERATE_CICD"), cfg.generate_ci)
    cfg.force_eol = _parse_bool(g("DOCKPILOT_FORCE_EOL"), cfg.force_eol)

    services_env = g("DOCKPILOT_SERVICES", "DOCKER_SERVICES")
    if services_env:
        cfg.services = [s.strip().lower() for s in services_env.split(",") if s.strip()]

    # Normalize base image names
    if cfg.base_image == "debian":
        cfg.base_image = "bookworm"
    if cfg.base_image == "ubuntu":
        # keep explicit but map to bookworm base for docker images; we note in decisions
        cfg.base_image = "bookworm"

    return cfg


def config_to_dict(cfg: Config) -> dict[str, Any]:
    """Compatibility helper (legacy shape) for gradual migration."""
    return {
        "project_path": cfg.project_path,
        "base_image": cfg.base_image,
        "php_version": cfg.php_version,
        "runtime": cfg.runtime,
        "profile": cfg.profile,
        "db_driver": cfg.db_driver,
        "db_name": cfg.db_name,
        "db_user": cfg.db_user,
        "db_password": cfg.db_password,
        "db_port": cfg.db_port,
        "services": cfg.services,
        "memory_budget_mb": cfg.memory_budget_mb,
        "app_port": cfg.app_port,
        "node_version": cfg.node_version,
        "generate_makefile": cfg.generate_makefile,
        "generate_ci": cfg.generate_ci,
        "force_eol": cfg.force_eol,
        "dry_run": cfg.dry_run,
        "no_interactive": cfg.no_interactive,
    }
