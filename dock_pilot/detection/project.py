"""Laravel project detection (read-only)."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProjectInfo:
    is_laravel: bool = False
    laravel_version: str | None = None  # e.g. "11.x"
    laravel_major: int | None = None
    app_name: str = "laravel"
    php_constraint_composer_json: str | None = None
    php_constraint_platform: str | None = None  # composer.json config.platform.php
    php_constraint_lock_platform: str | None = None  # composer.lock platform.php
    packages: list[str] = field(default_factory=list)  # composer.json require keys
    packages_dev: list[str] = field(default_factory=list)
    locked_packages: list[dict[str, Any]] = field(default_factory=list)  # name, version, require
    locked_packages_dev: list[dict[str, Any]] = field(default_factory=list)
    has_artisan: bool = False
    has_composer_json: bool = False
    has_composer_lock: bool = False
    env_keys: list[str] = field(default_factory=list)  # keys only, no values
    env_example_keys: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def _read_json(path: str) -> dict[str, Any] | None:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _read_env_keys(path: str) -> list[str]:
    """Read KEY names only. Never return values."""
    keys: list[str] = []
    if not os.path.exists(path):
        return keys
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    k = line.split("=", 1)[0].strip()
                    if re.match(r"^[A-Z][A-Z0-9_]*$", k):
                        keys.append(k)
    except Exception:
        pass
    return keys


def _parse_laravel_major(version: str) -> int | None:
    # version like "^11.0", "11.*", "v11.2.3", "12.x-dev"
    m = re.search(r"(\d+)", version or "")
    if not m:
        return None
    major = int(m.group(1))
    if 8 <= major <= 20:
        return major
    return None


def detect_project(project_path: str) -> ProjectInfo:
    info = ProjectInfo()
    composer_json_path = os.path.join(project_path, "composer.json")
    composer_lock_path = os.path.join(project_path, "composer.lock")
    artisan_path = os.path.join(project_path, "artisan")
    env_path = os.path.join(project_path, ".env")
    env_example_path = os.path.join(project_path, ".env.example")

    info.has_artisan = os.path.exists(artisan_path)
    info.has_composer_json = os.path.exists(composer_json_path)
    info.has_composer_lock = os.path.exists(composer_lock_path)

    composer = _read_json(composer_json_path) or {}
    lock = _read_json(composer_lock_path) or {}

    require = composer.get("require", {}) or {}
    require_dev = composer.get("require-dev", {}) or {}
    info.packages = sorted(require.keys())
    info.packages_dev = sorted(require_dev.keys())

    info.php_constraint_composer_json = require.get("php")
    config = composer.get("config", {}) or {}
    platform = config.get("platform", {}) or {}
    info.php_constraint_platform = platform.get("php")

    # composer.lock records the resolved runtime platform. It is a stronger pin
    # than package constraints and must be read before choosing a PHP image.
    lock_platform = lock.get("platform", {}) or {}
    lock_overrides = lock.get("platform-overrides", {}) or {}
    if isinstance(lock_platform, dict):
        info.php_constraint_lock_platform = lock_platform.get("php")
    if not info.php_constraint_lock_platform and isinstance(lock_overrides, dict):
        info.php_constraint_lock_platform = lock_overrides.get("php")

    # lock packages
    for pkg in (lock.get("packages", []) or []):
        if isinstance(pkg, dict):
            info.locked_packages.append({
                "name": pkg.get("name", ""),
                "version": pkg.get("version", ""),
                "require": pkg.get("require", {}) or {},
            })
    for pkg in (lock.get("packages-dev", []) or []):
        if isinstance(pkg, dict):
            info.locked_packages_dev.append({
                "name": pkg.get("name", ""),
                "version": pkg.get("version", ""),
                "require": pkg.get("require", {}) or {},
            })

    # Laravel detection
    framework_constraint = require.get("laravel/framework")
    framework_lock_version = None
    for pkg in info.locked_packages:
        if pkg["name"] == "laravel/framework":
            framework_lock_version = pkg.get("version")
            break

    if info.has_artisan or framework_constraint or framework_lock_version:
        info.is_laravel = True

    version_source = framework_lock_version or framework_constraint
    if version_source:
        major = _parse_laravel_major(str(version_source))
        if major:
            info.laravel_major = major
            info.laravel_version = f"{major}.x"
            info.reasons.append(f"Detected Laravel {info.laravel_version} from {'composer.lock' if framework_lock_version else 'composer.json'} (laravel/framework {version_source}).")
    elif info.has_artisan:
        info.reasons.append("Detected Laravel project by presence of artisan file (could not determine framework version).")

    # app name
    name = composer.get("name")
    if isinstance(name, str) and "/" in name:
        info.app_name = name.split("/")[-1].strip() or "laravel"
    elif isinstance(name, str) and name.strip():
        info.app_name = name.strip()
    else:
        info.app_name = os.path.basename(os.path.abspath(project_path)) or "laravel"
    # sanitize
    info.app_name = re.sub(r"[^a-zA-Z0-9_.-]+", "-", info.app_name).strip("-").lower() or "laravel"

    # env keys only (prefer .env.example)
    info.env_example_keys = _read_env_keys(env_example_path)
    info.env_keys = _read_env_keys(env_path)
    if info.env_example_keys:
        info.reasons.append("Read .env.example keys for service inference (values not read).")
    elif info.env_keys:
        info.reasons.append("Read .env keys for service inference (.env.example missing); values were not read.")

    return info
