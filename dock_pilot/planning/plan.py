"""BuildPlan: single source of truth for generation (pure)."""
from __future__ import annotations

from dataclasses import dataclass, field

from ..config import Config
from ..detection.extensions import ExtensionResult
from ..detection.frontend import FrontendResult
from ..detection.php import PhpResolution
from ..detection.project import ProjectInfo
from ..detection.services import ServiceResult
from ..knowledge.matrix import DB_DRIVER_MAP, VERIFIED_IMAGES
from .runtime import resolve_runtime
from .tuning import TuningResult, compute_tuning


@dataclass
class ServicePlan:
    name: str
    kind: str  # db|redis|mail|search|storage|websocket|app|web|worker|scheduler|init|node
    enabled: bool = True
    image: str = ""
    port: str | None = None
    internal_port: str | None = None
    reason: str = ""
    profile: str = "always"  # always|dev|prod
    healthcheck: str | None = None
    volumes: list[str] = field(default_factory=list)
    environment: dict[str, str] = field(default_factory=dict)


@dataclass
class BuildPlan:
    project_name: str
    project_path: str
    is_laravel: bool
    laravel_version: str | None
    laravel_major: int | None

    # PHP
    php_version: str
    php_version_reason: str
    php_base_os: str  # bookworm|alpine
    php_image: str

    # Runtime
    runtime: str
    web_server: str
    octane_server: str = "frankenphp"
    octane_max_requests: int = 500

    # Extensions
    extensions: list[str] = field(default_factory=list)
    extension_reasons: dict[str, str] = field(default_factory=dict)

    # Services
    services: list[ServicePlan] = field(default_factory=list)
    db_driver: str = "mysql"
    db_port: str = "3306"

    # Frontend
    has_node: bool = False
    bundler: str = "none"
    package_manager: str = "npm"
    node_version: str = "22"
    node_install_command: str = ""
    node_build_command: str = ""

    # Tuning
    tuning: TuningResult | None = None
    memory_budget_mb: int = 2048

    # Config
    profile: str = "dev"
    app_port: int = 8000
    generate_makefile: bool = True
    generate_ci: bool = False
    dry_run: bool = False
    db_name: str = "laravel"
    db_user: str = "laravel"
    db_password: str = "change-me"

    # Meta / AI context
    decisions: list[dict[str, str]] = field(default_factory=list)  # {decision, reason}
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    glibc_required: bool = False
    glibc_reasons: list[str] = field(default_factory=list)
    shared_hosting_safe: bool = False
    special_stack: list[str] = field(default_factory=list)
    detected_packages: list[str] = field(default_factory=list)
    detected_env_keys: list[str] = field(default_factory=list)
    locked_package_count: int = 0

    def add_decision(self, decision: str, reason: str) -> None:
        self.decisions.append({"decision": decision, "reason": reason})

    def get_service(self, name: str) -> ServicePlan | None:
        for s in self.services:
            if s.name == name:
                return s
        return None

    def enabled_services(self) -> list[ServicePlan]:
        return [s for s in self.services if s.enabled]


def _resolve_base_os(requested: str, glibc_required: bool, glibc_reasons: list[str]) -> tuple[str, str]:
    """Return (base_os, reason). Alpine is the default unless glibc is required."""
    r = (requested or "alpine").lower()
    if glibc_required:
        why = "; ".join(glibc_reasons) if glibc_reasons else "detected glibc-only dependency"
        return "bookworm", f"Overrode base to bookworm because glibc compatibility is required: {why}."
    if r == "alpine":
        return "alpine", "Alpine selected (smallest official PHP image; no glibc-only dependency detected)."
    if r in ("debian", "bookworm", "ubuntu"):
        return "bookworm", "Debian bookworm-slim explicitly selected (stable glibc base)."
    return "alpine", f"Unknown base '{requested}'; defaulted to alpine (smallest official image)."


def _detect_glibc_requirement(
    info: ProjectInfo,
    exts: ExtensionResult,
    services: ServiceResult,
    frontend: FrontendResult,
    runtime: str,
) -> list[str]:
    """List detected dependencies that require glibc rather than musl."""
    reasons: list[str] = []
    if services.db_driver == "sqlsrv" or {"pdo_sqlsrv", "sqlsrv"} & set(exts.extensions):
        reasons.append("SQL Server PDO/ODBC driver (pdo_sqlsrv/sqlsrv) is Debian/Ubuntu-only")
    known = {p.lower() for p in info.packages + info.packages_dev}
    for pkg in info.locked_packages + info.locked_packages_dev:
        name = pkg.get("name")
        if isinstance(name, str):
            known.add(name.lower())
    if any(p in known for p in ("spatie/browsershot", "spatie/laravel-pdf")):
        reasons.append("Chromium/Browsershot PDF stack ships glibc binaries")
    if frontend.prisma:
        reasons.append("Prisma query engine binaries are validated against glibc by default")
    # Octane itself is supported on Alpine; do not force bookworm. Only the
    # concrete edge cases above (sqlsrv, Chromium, Prisma) trigger an override.
    return reasons


def _detect_special_stack(info: ProjectInfo, frontend: FrontendResult) -> list[str]:
    out: list[str] = []
    known = {p.lower() for p in info.packages + info.packages_dev}
    if {"ramsey/uuid", "symfony/uid"} & known:
        out.append("UUIDv7-capable identifier library detected (ramsey/uuid or symfony/uid)")
    if frontend.prisma:
        out.append("Prisma (JS ORM) detected")
    if frontend.tailwind_v4:
        out.append("Tailwind CSS v4 detected")
    if frontend.bundler == "vite":
        out.append("Vite asset pipeline detected")
    return out


def build_plan(
    config: Config,
    info: ProjectInfo,
    php: PhpResolution,
    exts: ExtensionResult,
    services: ServiceResult,
    frontend: FrontendResult,
) -> BuildPlan:
    runtime_decision = resolve_runtime(config.runtime, info)
    glibc_reasons = _detect_glibc_requirement(info, exts, services, frontend, runtime_decision.runtime)
    glibc_required = bool(glibc_reasons)
    base_os, base_reason = _resolve_base_os(config.base_image, glibc_required, glibc_reasons)
    special_stack = _detect_special_stack(info, frontend)

    # PHP image (tags verified against Docker Hub; see VERIFIED_IMAGES).
    if runtime_decision.runtime in ("frankenphp", "octane"):
        # Octane runs on FrankenPHP; Alpine remains the default unless an edge
        # dependency above requires glibc.
        php_image = VERIFIED_IMAGES["frankenphp"].format(version=php.version, os=base_os)
    else:
        php_image = VERIFIED_IMAGES["php_fpm"].format(version=php.version, os=base_os)

    plan = BuildPlan(
        project_name=info.app_name,
        project_path=config.project_path,
        is_laravel=info.is_laravel,
        laravel_version=info.laravel_version,
        laravel_major=info.laravel_major,
        php_version=php.version,
        php_version_reason=php.reason,
        php_base_os=base_os,
        php_image=php_image,
        runtime=runtime_decision.runtime,
        web_server=runtime_decision.web_server,
        octane_server=runtime_decision.octane_server,
        octane_max_requests=runtime_decision.max_requests,
        extensions=exts.extensions,
        extension_reasons=exts.reasons,
        db_driver=services.db_driver,
        db_port=services.db_port or "3306",
        has_node=frontend.has_node and frontend.bundler != "none",
        bundler=frontend.bundler,
        package_manager=frontend.package_manager,
        node_version=config.node_version or frontend.node_version,
        node_install_command=frontend.install_command,
        node_build_command=frontend.build_command,
        memory_budget_mb=config.memory_budget_mb,
        profile=config.profile,
        app_port=config.app_port,
        generate_makefile=config.generate_makefile,
        generate_ci=config.generate_ci,
        dry_run=config.dry_run,
        db_name=config.db_name,
        db_user=config.db_user,
        db_password=config.db_password,
        warnings=[],
        notes=[],
        glibc_required=glibc_required,
        glibc_reasons=glibc_reasons,
        shared_hosting_safe=services.shared_hosting_safe,
        special_stack=special_stack,
        detected_packages=sorted(info.packages + info.packages_dev),
        detected_env_keys=sorted(set(info.env_example_keys or info.env_keys)),
        locked_package_count=len(info.locked_packages) + len(info.locked_packages_dev),
    )

    # Decisions
    plan.add_decision(f"PHP {php.version}", php.reason)
    plan.add_decision(f"Base image {base_os}", base_reason)
    plan.add_decision(f"PHP image {php_image}", f"Selected {php_image} for runtime={runtime_decision.runtime} and base={base_os}.")
    for r in runtime_decision.reasons:
        plan.add_decision("Runtime", r)
    plan.warnings.extend(php.warnings)
    plan.warnings.extend(runtime_decision.warnings)
    plan.warnings.extend(services.warnings)
    plan.warnings.extend(exts.notes)
    if glibc_required and config.base_image == "alpine":
        plan.warnings.append("Requested Alpine was overridden to bookworm: " + "; ".join(glibc_reasons) + ".")
    if special_stack:
        plan.add_decision("Detected stack signals", "; ".join(special_stack) + ".")
    if services.shared_hosting_safe:
        plan.add_decision("Shared-hosting-safe", "No privileged sidecars selected; SQLite/local disk/sync queue keep the stack unprivileged.")

    # Extensions decision summary
    plan.add_decision(
        f"Extensions ({len(exts.extensions)})",
        "Selected: " + ", ".join(exts.extensions) + ".",
    )

    # Services
    service_names: list[str] = []

    # app service (always)
    plan.services.append(ServicePlan(
        name="app",
        kind="app",
        enabled=True,
        image=php_image,
        reason="PHP application container.",
        profile="always",
    ))
    service_names.append("app")

    # web server (nginx) for fpm
    if runtime_decision.runtime == "fpm":
        plan.services.append(ServicePlan(
            name="web",
            kind="web",
            enabled=True,
            image=VERIFIED_IMAGES["nginx"],
            port=str(config.app_port),
            internal_port="80",
            reason="Nginx web server sidecar for php-fpm.",
            profile="always",
        ))
        service_names.append("nginx")
    else:
        # frankenphp/octane serves directly
        plan.services.append(ServicePlan(
            name="web",
            kind="web",
            enabled=False,
            reason="No nginx sidecar needed; FrankenPHP serves HTTP directly.",
            profile="always",
        ))

    # DB
    if services.needs_db:
        meta = DB_DRIVER_MAP.get(services.db_driver, DB_DRIVER_MAP["mysql"])
        db_image = meta["image"]
        # adjust alpine variant if requested and supported
        if base_os == "alpine" and services.db_driver in ("pgsql", "postgres", "postgresql"):
            db_image = "postgres:17-alpine"
        elif base_os == "alpine" and services.db_driver in ("mysql",):
            db_image = "mysql:8.4"  # oraclelinux based; no alpine official
        plan.services.append(ServicePlan(
            name="db",
            kind="db",
            enabled=True,
            image=db_image,
            port=services.db_port or meta["port"],
            internal_port=meta["port"],
            reason=next((r for r in services.reasons if "DB_CONNECTION" in r or "database" in r.lower()), "Database service."),
            profile="always",
            healthcheck=meta["health"],
        ))
        service_names.append(meta["service"])

    # Redis
    if services.needs_redis:
        plan.services.append(ServicePlan(
            name="redis",
            kind="redis",
            enabled=True,
            image=VERIFIED_IMAGES["redis"],
            port="6379",
            internal_port="6379",
            reason=next((r for r in services.reasons if "Redis service" in r), "Redis service."),
            profile="always",
            healthcheck="redis",
        ))
        service_names.append("redis")

    # Queue worker
    if services.needs_queue_worker:
        plan.services.append(ServicePlan(
            name="worker",
            kind="worker",
            enabled=True,
            image=php_image,
            reason=next((r for r in services.reasons if "worker" in r.lower() or "Horizon" in r), "Queue worker service."),
            profile="always",
        ))
        service_names.append("horizon" if services.needs_horizon else "worker")

    # Scheduler
    if services.needs_scheduler:
        plan.services.append(ServicePlan(
            name="scheduler",
            kind="scheduler",
            enabled=True,
            image=php_image,
            reason="Laravel scheduler (schedule:work).",
            profile="always",
        ))
        service_names.append("scheduler")

    # Mailpit (dev only)
    if services.needs_mailpit:
        plan.services.append(ServicePlan(
            name="mailpit",
            kind="mail",
            enabled=True,
            image=VERIFIED_IMAGES["mailpit"],
            port="8025",
            internal_port="8025",
            reason="Mailpit for local email capture (dev profile).",
            profile="dev",
        ))

    # Meilisearch
    if services.needs_meilisearch:
        plan.services.append(ServicePlan(
            name="meilisearch",
            kind="search",
            enabled=True,
            image=VERIFIED_IMAGES["meilisearch"],
            port="7700",
            internal_port="7700",
            reason="Meilisearch search engine for Scout.",
            profile="always",
            healthcheck="meilisearch",
        ))

    # Typesense
    if services.needs_typesense:
        plan.services.append(ServicePlan(
            name="typesense",
            kind="search",
            enabled=True,
            image=VERIFIED_IMAGES["typesense"],
            port="8108",
            internal_port="8108",
            reason="Typesense search engine for Scout.",
            profile="always",
            healthcheck="typesense",
        ))

    # MinIO (dev) + one-shot bucket initializer.
    if services.needs_minio:
        plan.services.append(ServicePlan(
            name="minio",
            kind="storage",
            enabled=True,
            image=VERIFIED_IMAGES["minio"],
            port="9000",
            internal_port="9000",
            reason="MinIO S3-compatible storage for local dev.",
            profile="dev",
            healthcheck="minio",
        ))
        plan.services.append(ServicePlan(
            name="minio-init",
            kind="init",
            enabled=True,
            image=VERIFIED_IMAGES["minio_init"],
            reason="Creates the local Laravel bucket once MinIO is healthy (one-shot, no healthcheck by design).",
            profile="dev",
        ))
        plan.add_decision(
            "MinIO image",
            f"Used Docker Hub-verified mirror {VERIFIED_IMAGES['minio']}; the upstream minio/minio Docker Hub tag is no longer published.",
        )

    # Reverb
    if services.needs_reverb:
        plan.services.append(ServicePlan(
            name="reverb",
            kind="websocket",
            enabled=True,
            image=php_image,
            port="8080",
            internal_port="8080",
            reason="Laravel Reverb websocket server.",
            profile="always",
        ))
        service_names.append("reverb")

    # Tuning
    plan.tuning = compute_tuning(service_names, config.memory_budget_mb, config.profile, php.version)
    plan.warnings.extend(plan.tuning.warnings)

    # Horizon means no separate plain worker; mark
    if services.needs_horizon:
        # rename worker reason
        for s in plan.services:
            if s.name == "worker":
                s.reason = "Horizon queue manager (replaces queue:work)."

    # scheduler/queue decisions
    for r in services.reasons:
        plan.add_decision("Services", r)

    if frontend.has_node:
        plan.add_decision("Frontend", f"Bundler={frontend.bundler}, package_manager={frontend.package_manager}, node={plan.node_version}.")
        for r in frontend.reasons:
            plan.add_decision("Frontend", r)
    else:
        for r in frontend.reasons:
            plan.add_decision("Frontend", r)

    # Validate plan basics
    _validate_plan(plan, config)
    return plan


def _validate_plan(plan: BuildPlan, config: Config) -> None:
    # port uniqueness
    ports: dict[str, str] = {}
    for s in plan.enabled_services():
        if s.port:
            if s.port in ports:
                plan.warnings.append(f"Port conflict: {s.name} and {ports[s.port]} both use host port {s.port}.")
            else:
                ports[s.port] = s.name
    # PHP/EOL
    # handled in php resolver but double-check
    # memory
    if plan.tuning and plan.tuning.total_mb > plan.tuning.budget_mb:
        plan.warnings.append(f"Memory allocation {plan.tuning.total_mb}MB exceeds budget {plan.tuning.budget_mb}MB.")
    # runtime compatibility
    if plan.runtime == "octane" and plan.php_base_os == "alpine":
        plan.warnings.append("Octane + Alpine can work but may have musl-related edge cases; bookworm is recommended.")
    # sqlite + db service
    if plan.db_driver == "sqlite":
        plan.add_decision("Database", "SQLite selected: no DB container; ensure database file is persisted via volume.")
