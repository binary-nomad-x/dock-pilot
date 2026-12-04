"""Runtime strategy resolution (pure)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

from . import __doc__  # noqa
from ..detection.project import ProjectInfo


@dataclass
class RuntimeDecision:
    runtime: str  # fpm|frankenphp|octane
    web_server: str  # nginx|caddy|frankenphp|none
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    octane_server: str = "frankenphp"  # when runtime==octane
    max_requests: int = 500


def resolve_runtime(requested: str, info: ProjectInfo) -> RuntimeDecision:
    requested = (requested or "fpm").lower()
    known = {p.lower() for p in info.packages}
    for pkg in info.locked_packages:
        n = pkg.get("name")
        if isinstance(n, str):
            known.add(n.lower())
    has_octane = "laravel/octane" in known

    if requested not in ("fpm", "frankenphp", "octane"):
        return RuntimeDecision(
            runtime="fpm",
            web_server="nginx",
            reasons=[f"Unknown runtime '{requested}' requested; falling back to fpm+nginx (safest default)."],
            warnings=[f"Unsupported runtime '{requested}' ignored."],
        )

    if requested == "octane":
        reasons = ["Runtime 'octane' selected: using FrankenPHP worker mode via `php artisan octane:frankenphp`."]
        warnings = []
        if not has_octane:
            warnings.append("laravel/octane was not found in composer dependencies. Generated config assumes Octane will be installed (`composer require laravel/octane`).")
        warnings.append("Octane keeps the app in memory: avoid singletons/static mutable state leaks between requests. Review app state carefully.")
        reasons.append("Octane worker will run with --max-requests=500 to limit memory leak blast radius.")
        return RuntimeDecision(
            runtime="octane",
            web_server="frankenphp",
            reasons=reasons,
            warnings=warnings,
            octane_server="frankenphp",
            max_requests=500,
        )

    if requested == "frankenphp":
        return RuntimeDecision(
            runtime="frankenphp",
            web_server="caddy",
            reasons=["Runtime 'frankenphp' selected: using dunglas/frankenphp with Caddy (HTTP/2+3), no nginx sidecar."],
            warnings=[],
        )

    # fpm default
    reasons = ["Runtime 'fpm' selected (default/safest): php-fpm + nginx sidecar."]
    if has_octane:
        reasons.append("laravel/octane is present in dependencies; you can opt into --runtime=octane for worker mode (not auto-selected).")
    return RuntimeDecision(runtime="fpm", web_server="nginx", reasons=reasons, warnings=[])
