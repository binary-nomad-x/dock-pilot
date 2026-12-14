"""PHP version resolution engine (read-only)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from ..knowledge.matrix import (
    LARAVEL_PHP_FLOORS,
    PHP_DEFAULT,
    PHP_EOL,
    PHP_SUPPORTED,
    REASONABLE_PHP_MAX,
    normalize_php_version,
    php_major_minor,
    version_gte,
    version_lt,
)
from .project import ProjectInfo


@dataclass
class PhpResolution:
    version: str
    reason: str
    source: str  # pin|lock|framework|default
    eol: bool = False
    warnings: list[str] = field(default_factory=list)
    intersection_min: str | None = None
    intersection_max: str | None = None


def _read_pin_file(project_path: str) -> tuple[str, str] | None:
    """Return (version, source_file) if a pin is found."""
    # .php-version
    for name in (".php-version",):
        p = os.path.join(project_path, name)
        if os.path.exists(p):
            try:
                raw = open(p, encoding="utf-8", errors="ignore").read().strip()
                v = normalize_php_version(raw)
                if v:
                    return v, name
            except Exception:
                pass
    # .tool-versions (asdf): line like "php 8.3.12"
    p = os.path.join(project_path, ".tool-versions")
    if os.path.exists(p):
        try:
            for line in open(p, encoding="utf-8", errors="ignore"):
                m = re.match(r"^\s*php\s+(\d+\.\d+(?:\.\d+)?)", line.strip())
                if m:
                    v = normalize_php_version(m.group(1))
                    if v:
                        return v, ".tool-versions"
        except Exception:
            pass
    return None


def _parse_constraint_min_max(constraint: str) -> tuple[str | None, str | None]:
    """
    Parse a composer php constraint into (min_inclusive, max_exclusive_or_none).
    Handles common forms: ^8.2, >=8.2, ~8.2.0, 8.2.*, >=8.1 <8.4, ^8.1|^8.2, 8.1.*|8.2.*|8.3.*
    Conservative: returns the loosest min that satisfies any alternative, and tightest max if all alternatives imply it.
    """
    if not constraint:
        return None, None
    # Split on || or | (alternatives)
    alts = re.split(r"\s*\|\|?\s*", constraint.strip())
    alt_mins: list[str] = []
    alt_maxes: list[str | None] = []
    for alt in alts:
        alt = alt.strip()
        if not alt or alt == "*":
            continue
        # find all comparators
        parts = re.findall(r"(>=|<=|>|<|\^|~|=)?\s*(\d+(?:\.\d+){1,2}(?:\.\*)?)", alt)
        if not parts:
            # try bare number
            m = re.search(r"(\d+)\.(\d+)", alt)
            if m:
                v = f"{m.group(1)}.{m.group(2)}"
                alt_mins.append(v)
                alt_maxes.append(None)
            continue
        local_min: str | None = None
        local_max: str | None = None
        for op, ver in parts:
            op = op or "="
            ver_norm = ver.replace(".*", "")
            v = normalize_php_version(ver_norm)
            if not v:
                continue
            major, minor = php_major_minor(v)
            if op == "^":
                # ^8.2 => >=8.2 <9.0 (or <8.3? no, caret means same major)
                local_min = _max_version(local_min, v)
                # caret upper bound: next major
                local_max = _min_version(local_max, f"{major + 1}.0")
            elif op == "~":
                # ~8.2.0 => >=8.2.0 <8.3.0 ; ~8.2 => >=8.2 <9.0 (rare)
                local_min = _max_version(local_min, v)
                if len(ver_norm.split(".")) >= 3:
                    local_max = _min_version(local_max, f"{major}.{minor + 1}")
                else:
                    local_max = _min_version(local_max, f"{major + 1}.0")
            elif op == ">=":
                local_min = _max_version(local_min, v)
            elif op == ">":
                # >8.1 means >=8.2 effectively for minor versions
                local_min = _max_version(local_min, f"{major}.{minor + 1}")
            elif op == "<":
                local_max = _min_version(local_max, v)
            elif op == "<=":
                local_max = _min_version(local_max, f"{major}.{minor + 1}")
            elif op == "=":
                local_min = _max_version(local_min, v)
                local_max = _min_version(local_max, f"{major}.{minor + 1}")
            else:
                local_min = _max_version(local_min, v)
        if local_min:
            alt_mins.append(local_min)
            alt_maxes.append(local_max)
        elif local_max:
            # only upper bound
            alt_mins.append("0.0")
            alt_maxes.append(local_max)

    if not alt_mins:
        return None, None
    # For alternatives (|) the package accepts any of them, so the effective min is the lowest min
    # (most permissive) BUT for our purpose we want a PHP that satisfies the constraint: we can pick any.
    # However for intersection across packages we need a single PHP that satisfies ALL packages.
    # The safest is: overall min = min of alt_mins? No - that would be too loose.
    # Better: use the most restrictive common choice. But easier: compute per-alt feasibility later.
    # Pragmatic approach: take the lowest min among alts (package allows that) but also note max.
    # For intersection we will check candidate versions against the original constraint via satisfies().
    overall_min = min(alt_mins, key=lambda x: php_major_minor(x))
    # max: only if all alternatives share an upper bound
    maxes = [m for m in alt_maxes if m is not None]
    overall_max = min(maxes, key=lambda x: php_major_minor(x)) if len(maxes) == len(alt_maxes) and maxes else None
    return overall_min, overall_max


def _max_version(a: str | None, b: str) -> str:
    if a is None:
        return b
    return b if version_gte(b, a) else a


def _min_version(a: str | None, b: str) -> str:
    if a is None:
        return b
    return b if version_lt(b, a) else a


def _satisfies(candidate: str, constraint: str) -> bool:
    """Check if candidate (major.minor) satisfies a composer constraint. Conservative."""
    if not constraint or constraint.strip() == "*":
        return True
    alts = re.split(r"\s*\|\|?\s*", constraint.strip())
    for alt in alts:
        if _satisfies_alt(candidate, alt.strip()):
            return True
    return False


def _satisfies_alt(candidate: str, alt: str) -> bool:
    if not alt or alt == "*":
        return True
    parts = re.findall(r"(>=|<=|>|<|\^|~|=)?\s*(\d+(?:\.\d+){1,2}(?:\.\*)?)", alt)
    if not parts:
        return True
    for op, ver in parts:
        op = op or "="
        ver_norm = ver.replace(".*", "")
        v = normalize_php_version(ver_norm)
        if not v:
            continue
        major, minor = php_major_minor(v)
        cmaj, cmin = php_major_minor(candidate)
        if op == "^":
            if (cmaj, cmin) < (major, minor):
                return False
            if cmaj != major:
                return False
        elif op == "~":
            if (cmaj, cmin) < (major, minor):
                return False
            ver_parts = ver_norm.split(".")
            if len(ver_parts) >= 3:
                if not (cmaj == major and cmin == minor):
                    return False
            else:
                if cmaj != major:
                    return False
        elif op == ">=":
            if (cmaj, cmin) < (major, minor):
                return False
        elif op == ">":
            if (cmaj, cmin) <= (major, minor):
                return False
        elif op == "<":
            if (cmaj, cmin) >= (major, minor):
                return False
        elif op == "<=":
            if (cmaj, cmin) > (major, minor):
                return False
        elif op == "=":
            if ver.endswith(".*"):
                if cmaj != major or cmin != minor:
                    return False
            else:
                if (cmaj, cmin) != (major, minor):
                    return False
    return True


def _collect_php_constraints(info: ProjectInfo) -> list[tuple[str, str]]:
    """Collect (source, constraint) pairs from lock packages."""
    out: list[tuple[str, str]] = []
    for pkg in info.locked_packages:
        req = pkg.get("require", {}) or {}
        php = req.get("php")
        if php and isinstance(php, str):
            out.append((pkg.get("name", "unknown"), php))
    return out


def resolve_php_version(
    project_path: str,
    info: ProjectInfo,
    requested: str | None = None,
    profile: str = "dev",
    force_eol: bool = False,
) -> PhpResolution:
    warnings: list[str] = []

    # 1. Explicit request / pin files / platform config
    if requested:
        v = normalize_php_version(requested)
        if v:
            return _finalize(v, f"Used PHP {v} as explicitly requested.", "pin", warnings, profile, force_eol)

    pin = _read_pin_file(project_path)
    if pin:
        v, src = pin
        return _finalize(v, f"Used PHP {v} from {src} pin file.", "pin", warnings, profile, force_eol)

    if info.php_constraint_platform:
        v = normalize_php_version(info.php_constraint_platform)
        if v:
            return _finalize(v, f"Used PHP {v} from composer.json config.platform.php (explicit platform pin).", "pin", warnings, profile, force_eol)

    if info.php_constraint_lock_platform:
        v = normalize_php_version(info.php_constraint_lock_platform)
        if v:
            return _finalize(
                v,
                f"Used PHP {v} from composer.lock platform.php={info.php_constraint_lock_platform} "
                "(resolved platform pin takes precedence over package constraints).",
                "pin",
                warnings,
                profile,
                force_eol,
            )

    # 2. composer.lock intersection
    constraints = _collect_php_constraints(info)
    if constraints:
        candidates = [v for v in PHP_SUPPORTED if version_gte(v, "8.0")]
        # Also consider 8.5 as known
        satisfying: list[str] = []
        min_floor: str | None = None
        max_ceiling: str | None = None
        for _, constraint in constraints:
            cmin, cmax = _parse_constraint_min_max(constraint)
            if cmin and cmin != "0.0":
                min_floor = _max_version(min_floor, cmin)
            if cmax:
                max_ceiling = _min_version(max_ceiling, cmax)
        for cand in candidates:
            ok = True
            for _, constraint in constraints:
                if not _satisfies(cand, constraint):
                    ok = False
                    break
            if ok:
                satisfying.append(cand)
        if satisfying:
            # pick newest supported within intersection, but cap to REASONABLE_PHP_MAX unless only newer satisfies
            preferred = [v for v in satisfying if not version_lt(REASONABLE_PHP_MAX, v)]  # <= reasonable max
            chosen = preferred[0] if preferred else satisfying[0]
            # but also prefer newest overall in satisfying (spec says newest supported in intersection)
            chosen = satisfying[0]  # PHP_SUPPORTED is newest-first
            # be conservative: if chosen > REASONABLE_PHP_MAX, prefer REASONABLE_PHP_MAX if it satisfies
            if version_lt(REASONABLE_PHP_MAX, chosen) and REASONABLE_PHP_MAX in satisfying:
                chosen = REASONABLE_PHP_MAX
            reason = f"Chose PHP {chosen} from composer.lock constraint intersection across {len(constraints)} packages"
            if min_floor:
                reason += f" (floor >= {min_floor}"
                if max_ceiling:
                    reason += f", < {max_ceiling}"
                reason += ")"
            reason += "."
            # special note for Symfony 8 / Laravel 13.3+
            if info.laravel_major == 13 and version_lt(chosen, "8.4"):
                # check if 8.4 was required but not chosen
                pass
            if info.laravel_major == 13 and any("symfony/" in n for n, _ in constraints):
                # detect if any symfony constraint forces 8.4
                for name, constraint in constraints:
                    if name.startswith("symfony/") and not _satisfies("8.3", constraint) and _satisfies("8.4", constraint):
                        warnings.append(f"{name} requires PHP that excludes 8.3 (constraint: {constraint}); PHP 8.4+ needed.")
                        break
            res = _finalize(chosen, reason, "lock", warnings, profile, force_eol)
            res.intersection_min = min_floor
            res.intersection_max = max_ceiling
            return res
        else:
            warnings.append("No supported PHP version satisfied all composer.lock PHP constraints; falling back to framework floor.")

    # 3. Framework floor
    if info.laravel_major and info.laravel_major in LARAVEL_PHP_FLOORS:
        floor = LARAVEL_PHP_FLOORS[info.laravel_major]
        # pick newest supported >= floor, capped reasonably
        for cand in PHP_SUPPORTED:
            if version_gte(cand, floor) and not version_lt(REASONABLE_PHP_MAX, cand):
                return _finalize(cand, f"Chose PHP {cand} based on Laravel {info.laravel_major}.x floor (>= {floor}); no lock intersection available.", "framework", warnings, profile, force_eol)
        return _finalize(floor, f"Chose PHP {floor} from Laravel {info.laravel_major}.x minimum floor.", "framework", warnings, profile, force_eol)

    # 4. Default
    return _finalize(PHP_DEFAULT, f"Chose PHP {PHP_DEFAULT} as safe default (no pin/lock/framework constraint found).", "default", warnings, profile, force_eol)


def _finalize(version: str, reason: str, source: str, warnings: list[str], profile: str, force_eol: bool) -> PhpResolution:
    eol = version in PHP_EOL
    if eol:
        msg = f"PHP {version} is end-of-life (no security support)."
        if profile == "production" and not force_eol:
            msg += " Refused for production profile; use --force-eol to override (not recommended)."
            # bump to lowest supported non-EOL
            version = "8.2"
            reason = reason + f" Bumped to PHP {version} because {msg}"
            eol = False
            warnings.append(msg)
        else:
            warnings.append(msg + (" Proceeding due to --force-eol." if force_eol else ""))
    return PhpResolution(version=version, reason=reason, source=source, eol=eol, warnings=warnings)
