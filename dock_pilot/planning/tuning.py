"""Resource tuning calculations (pure, no disk)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class FpmTuning:
    pm: str = "dynamic"
    max_children: int = 5
    start_servers: int = 2
    min_spare_servers: int = 1
    max_spare_servers: int = 3
    avg_proc_mb: int = 64
    reserved_mb: int = 0


@dataclass
class OpcacheTuning:
    enable: int = 1
    memory_consumption: int = 192
    interned_strings_buffer: int = 16
    max_accelerated_files: int = 20000
    validate_timestamps: int = 0
    revalidate_freq: int = 0
    jit: str = ""
    jit_buffer_size: str = "0"


@dataclass
class ServiceMemory:
    name: str
    mb: int
    note: str = ""


@dataclass
class TuningResult:
    fpm: FpmTuning
    opcache: OpcacheTuning
    service_memory: List[ServiceMemory] = field(default_factory=list)
    total_mb: int = 0
    budget_mb: int = 2048
    warnings: List[str] = field(default_factory=list)


def compute_fpm(budget_mb: int, avg_proc_mb: int = 64) -> FpmTuning:
    # Reserve 50% of budget for PHP-FPM workers (rest for DB/redis/nginx/os overhead)
    fpm_budget = max(128, int(budget_mb * 0.5))
    max_children = max(2, fpm_budget // max(16, avg_proc_mb))
    # sane caps
    max_children = min(max_children, 64)
    start_servers = max(1, min(max_children, max(2, max_children // 4)))
    min_spare_servers = max(1, start_servers // 2)
    max_spare_servers = max(start_servers, min(max_children, start_servers * 2))
    return FpmTuning(
        pm="dynamic",
        max_children=max_children,
        start_servers=start_servers,
        min_spare_servers=min_spare_servers,
        max_spare_servers=max_spare_servers,
        avg_proc_mb=avg_proc_mb,
        reserved_mb=fpm_budget,
    )


def compute_opcache(profile: str, php_version: str) -> OpcacheTuning:
    is_prod = profile == "production"
    # JIT only PHP 8.3+ (spec says "jit=tracing w/ 64M buffer (PHP 8.3+ only)")
    major_minor = tuple(int(x) for x in php_version.split(".")[:2])
    jit_ok = major_minor >= (8, 3)
    if is_prod:
        return OpcacheTuning(
            enable=1,
            memory_consumption=192,
            interned_strings_buffer=16,
            max_accelerated_files=20000,
            validate_timestamps=0,
            revalidate_freq=0,
            jit="tracing" if jit_ok else "",
            jit_buffer_size="64M" if jit_ok else "0",
        )
    return OpcacheTuning(
        enable=1,
        memory_consumption=128,
        interned_strings_buffer=16,
        max_accelerated_files=20000,
        validate_timestamps=1,
        revalidate_freq=0,
        jit="disable" if jit_ok else "",
        jit_buffer_size="0",
    )


def compute_service_memory(services: List[str], budget_mb: int) -> List[ServiceMemory]:
    """Allocate modest per-service memory hints (not hard docker limits, but guidance/tuning)."""
    # Baseline suggestions; actual docker limits set as a fraction.
    defaults: Dict[str, int] = {
        "app": 0,  # computed separately
        "nginx": 32,
        "mysql": 256,
        "mariadb": 256,
        "pgsql": 256,
        "redis": 64,
        "meilisearch": 128,
        "typesense": 128,
        "minio": 128,
        "mailpit": 32,
        "reverb": 64,
        "worker": 128,
        "scheduler": 64,
        "horizon": 128,
        "node": 256,
    }
    result: List[ServiceMemory] = []
    for s in services:
        mb = defaults.get(s, 64)
        # scale down for small budgets
        if budget_mb <= 1024:
            mb = max(32, mb // 2)
        note = "tuned"
        if s in ("mysql", "mariadb"):
            note = "innodb_buffer_pool_size tuned modestly"
        elif s == "pgsql":
            note = "shared_buffers/work_mem tuned modestly"
        elif s == "redis":
            note = "maxmemory set; eviction allkeys-lru (dev) / noeviction (prod)"
        result.append(ServiceMemory(name=s, mb=mb, note=note))
    return result


def compute_tuning(services: List[str], budget_mb: int, profile: str, php_version: str, avg_proc_mb: int = 64) -> TuningResult:
    fpm = compute_fpm(budget_mb, avg_proc_mb=avg_proc_mb)
    opcache = compute_opcache(profile, php_version)
    svc_mem = compute_service_memory(services, budget_mb)
    total = fpm.reserved_mb + sum(s.mb for s in svc_mem)
    warnings: List[str] = []
    if total > budget_mb:
        warnings.append(
            f"Estimated memory allocation ({total}MB) exceeds budget ({budget_mb}MB). Consider raising --memory-budget or reducing services."
        )
    return TuningResult(
        fpm=fpm,
        opcache=opcache,
        service_memory=svc_mem,
        total_mb=total,
        budget_mb=budget_mb,
        warnings=warnings,
    )
