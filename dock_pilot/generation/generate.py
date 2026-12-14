"""Generate Dock Pilot artifacts from a BuildPlan."""
from __future__ import annotations

import json
from typing import Any

from ..planning.plan import BuildPlan
from .renderer import TemplateRenderer
from .writer import FileWriter, WriteResult

GENERATED_FILES_BASE = [
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.dev.yml",
    "docker/nginx.conf",
    "docker/php.ini",
    "docker/www.conf",
    "docker/xdebug.ini",
    "docker/entrypoint.sh",
    ".env.docker.example",
    ".dockerignore",
    ".gitattributes",
    "AGENTS.md",
    "docs/ai-context/infrastructure-decisions.md",
    "docs/ai-context/project-metadata.json",
    "DOCKER_README.md",
]


def _generated_files(plan: BuildPlan) -> list[str]:
    files = list(GENERATED_FILES_BASE)
    if plan.generate_makefile:
        files.append("Makefile")
    if plan.generate_ci:
        files.append(".github/workflows/docker-ci.yml")
    return sorted(files)


def _plan_context(plan: BuildPlan) -> dict[str, Any]:
    t = plan.tuning
    generated_files = _generated_files(plan)
    metadata = {
        "project_name": plan.project_name,
        "laravel_version": plan.laravel_version,
        "laravel_major": plan.laravel_major,
        "php_version": plan.php_version,
        "php_image": plan.php_image,
        "php_base_os": plan.php_base_os,
        "glibc_required": plan.glibc_required,
        "glibc_reasons": plan.glibc_reasons,
        "runtime": plan.runtime,
        "web_server": plan.web_server,
        "profile": plan.profile,
        "db_driver": plan.db_driver,
        "db_port": plan.db_port,
        "extensions": plan.extensions,
        "services": [
            {"name": s.name, "kind": s.kind, "image": s.image, "port": s.port, "reason": s.reason}
            for s in plan.enabled_services()
        ],
        "frontend": {
            "bundler": plan.bundler,
            "package_manager": plan.package_manager,
            "node_version": plan.node_version,
            "prisma": "Prisma (JS ORM) detected" in plan.special_stack,
            "tailwind_v4": "Tailwind CSS v4 detected" in plan.special_stack,
        },
        "special_stack": plan.special_stack,
        "shared_hosting_safe": plan.shared_hosting_safe,
        "memory_budget_mb": plan.memory_budget_mb,
        "estimated_memory_mb": t.total_mb if t else 0,
        "estimated_vcpu": t.total_vcpu if t else 0.0,
        "detected_packages": plan.detected_packages,
        "locked_package_count": plan.locked_package_count,
        "env_keys": plan.detected_env_keys,  # keys only; never values
        "detected_env_keys": plan.detected_env_keys,  # template-compatible alias
        "decisions": plan.decisions,
        "warnings": plan.warnings,
        "generated_files": generated_files,
    }
    return {
        "project_name": plan.project_name,
        "laravel_version": plan.laravel_version,
        "laravel_major": plan.laravel_major,
        "php_version": plan.php_version,
        "php_base_os": plan.php_base_os,
        "php_image": plan.php_image,
        "runtime": plan.runtime,
        "web_server": plan.web_server,
        "octane_server": plan.octane_server,
        "octane_max_requests": plan.octane_max_requests,
        "extensions": plan.extensions,
        "extension_reasons": plan.extension_reasons,
        "services": plan.services,
        "has_db": any(s.enabled and s.kind == "db" and s.name == "db" for s in plan.services),
        "db_driver": plan.db_driver,
        "db_port": plan.db_port,
        "db_name": plan.db_name,
        "db_user": plan.db_user,
        "db_password": plan.db_password,  # placeholder only, never a real secret
        "db_image": next((s.image for s in plan.services if s.enabled and s.kind == "db"), ""),
        "minio_image": next((s.image for s in plan.services if s.name == "minio"), ""),
        "minio_init_image": next((s.image for s in plan.services if s.name == "minio-init"), ""),
        "has_redis": any(s.enabled and s.kind == "redis" for s in plan.services),
        "needs_worker": any(s.enabled and s.kind == "worker" for s in plan.services),
        "has_horizon": any("Horizon" in s.reason for s in plan.services if s.kind == "worker"),
        "needs_scheduler": any(s.enabled and s.kind == "scheduler" for s in plan.services),
        "needs_reverb": any(s.enabled and s.kind == "websocket" for s in plan.services),
        "needs_meilisearch": any(s.enabled and s.name == "meilisearch" for s in plan.services),
        "needs_typesense": any(s.enabled and s.name == "typesense" for s in plan.services),
        "needs_mailpit": any(s.enabled and s.kind == "mail" for s in plan.services),
        "needs_minio": any(s.enabled and s.kind == "storage" for s in plan.services),
        "has_node": plan.has_node,
        "bundler": plan.bundler,
        "package_manager": plan.package_manager,
        "node_version": plan.node_version,
        "node_install_command": plan.node_install_command,
        "node_build_command": plan.node_build_command,
        "health_path": "/up" if (plan.laravel_major or 0) >= 11 else "/",
        "app_port": plan.app_port,
        "app_env": "production" if plan.profile == "production" else "local",
        "app_debug": "false" if plan.profile == "production" else "true",
        "log_level": "warning" if plan.profile == "production" else "debug",
        "upload_max_filesize": "64M",
        "post_max_size": "64M",
        "max_execution_time": "60",
        "php_memory_limit": "256M",
        "opcache": t.opcache if t else None,
        "fpm": t.fpm if t else None,
        "tuning": t,
        "memory_budget_mb": plan.memory_budget_mb,
        "cpu_estimates": t.cpu_estimate_vcpu if t else {},
        "total_vcpu": t.total_vcpu if t else 0.0,
        "decisions": plan.decisions,
        "warnings": plan.warnings,
        "profile": plan.profile,
        "generate_ci": plan.generate_ci,
        "redis_maxmemory_mb": 64,
        "queue_driver": "redis" if any(s.enabled and s.kind == "redis" for s in plan.services) else "sync",
        "glibc_required": plan.glibc_required,
        "glibc_reasons": plan.glibc_reasons,
        "shared_hosting_safe": plan.shared_hosting_safe,
        "special_stack": plan.special_stack,
        "detected_packages": plan.detected_packages,
        "detected_env_keys": plan.detected_env_keys,  # template-compatible alias
        "locked_package_count": plan.locked_package_count,
        "generated_files": generated_files,
        "project_metadata_json": json.dumps(metadata, indent=2, sort_keys=True),
    }


def generate(plan: BuildPlan, output_dir: str | None = None) -> list[WriteResult]:
    output_dir = output_dir or plan.project_path
    renderer = TemplateRenderer()
    writer = FileWriter(output_dir, dry_run=plan.dry_run, backup=True)
    ctx = _plan_context(plan)

    # AI Context Layer first: durable decision memory is initialized before any
    # Docker configuration is written, so later edits can consult it.
    writer.write("AGENTS.md", renderer.render("AGENTS.md.j2", ctx))
    writer.write("docs/ai-context/infrastructure-decisions.md", renderer.render("ai-context/infrastructure-decisions.md.j2", ctx))
    writer.write("docs/ai-context/project-metadata.json", renderer.render("ai-context/project-metadata.json.j2", ctx))

    # Core files
    writer.write("Dockerfile", renderer.render("Dockerfile.j2", ctx))
    writer.write("docker-compose.yml", renderer.render("docker-compose.yml.j2", ctx))
    writer.write("docker-compose.dev.yml", renderer.render("docker-compose.dev.yml.j2", ctx))

    # docker/ support files
    writer.write("docker/nginx.conf", renderer.render("nginx.conf.j2", ctx))
    writer.write("docker/php.ini", renderer.render("php.ini.j2", ctx))
    writer.write("docker/www.conf", renderer.render("www.conf.j2", ctx))
    writer.write("docker/xdebug.ini", renderer.render("xdebug.ini.j2", ctx))
    writer.write("docker/entrypoint.sh", renderer.render("entrypoint.sh.j2", ctx), executable=True)

    # env / ignore / attrs
    writer.write(".env.docker.example", renderer.render("env.docker.example.j2", ctx))
    writer.write(".dockerignore", renderer.render("dockerignore.j2", ctx))
    writer.write(".gitattributes", renderer.render("gitattributes.j2", ctx))

    # Makefile
    if plan.generate_makefile:
        writer.write("Makefile", renderer.render("Makefile.j2", ctx))

    # CI
    if plan.generate_ci:
        writer.write(".github/workflows/docker-ci.yml", renderer.render("github-ci.yml.j2", ctx))

    # Docs
    writer.write("DOCKER_README.md", renderer.render("DOCKER_README.md.j2", ctx))

    return writer.results
