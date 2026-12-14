"""Dock Pilot CLI."""
from __future__ import annotations

import argparse
import os
import sys
import warnings
from typing import Any

from .config import Config, ConfigError, load_config_from_env
from .detection.extensions import detect_extensions
from .detection.frontend import detect_frontend
from .detection.php import resolve_php_version
from .detection.project import detect_project
from .detection.services import detect_services
from .generation.generate import generate
from .planning.plan import build_plan

EXIT_OK = 0
EXIT_VALIDATION = 1
EXIT_NOT_LARAVEL = 2
EXIT_DOCKER_MISSING = 3


def _eprint(msg: str) -> None:
    print(msg, file=sys.stderr)


def _supports_color() -> bool:
    return sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def _style(text: str, code: str) -> str:
    if not _supports_color():
        return text
    return f"\033[{code}m{text}\033[0m"


def _green(t: str) -> str: return _style(t, "32;1")
def _yellow(t: str) -> str: return _style(t, "33;1")
def _red(t: str) -> str: return _style(t, "31;1")
def _cyan(t: str) -> str: return _style(t, "36;1")
def _bold(t: str) -> str: return _style(t, "1")


def _print_header(title: str) -> None:
    print()
    print(_bold(_cyan(title)))
    print(_cyan("=" * len(title)))


def _print_kv(k: str, v: Any) -> None:
    print(f"  {_bold(k+':'):<28} {v}")


def _load_config(args: argparse.Namespace) -> Config:
    project_path = os.path.abspath(getattr(args, "path", None) or ".")
    cfg_file = getattr(args, "config", None)
    cfg = load_config_from_env(project_path, cfg_file)
    # CLI overrides
    if getattr(args, "runtime", None):
        cfg.runtime = args.runtime
    if getattr(args, "profile", None):
        cfg.profile = args.profile
    if getattr(args, "base_image", None):
        cfg.base_image = args.base_image
    if getattr(args, "php", None):
        cfg.php_version = args.php
    if getattr(args, "memory_budget", None):
        cfg.memory_budget_mb = int(args.memory_budget)
    if getattr(args, "app_port", None):
        cfg.app_port = int(args.app_port)
    if getattr(args, "dry_run", False):
        cfg.dry_run = True
    if getattr(args, "no_interactive", False):
        cfg.no_interactive = True
    if getattr(args, "force_eol", False):
        cfg.force_eol = True
    if getattr(args, "generate_ci", False):
        cfg.generate_ci = True
    cfg.project_path = project_path
    return cfg


def _detect_all(cfg: Config):
    info = detect_project(cfg.project_path)
    php = resolve_php_version(cfg.project_path, info, requested=cfg.php_version, profile=cfg.profile, force_eol=cfg.force_eol)
    services = detect_services(info, cfg.project_path)
    # allow config override for db
    db_driver = (cfg.db_driver or services.db_driver or "mysql").lower()
    exts = detect_extensions(info, db_driver=db_driver)
    frontend = detect_frontend(cfg.project_path)
    return info, php, services, exts, frontend


def _build_plan(cfg: Config):
    info, php, services, exts, frontend = _detect_all(cfg)
    if not cfg.db_driver:
        cfg.db_driver = services.db_driver
    plan = build_plan(cfg, info, php, exts, services, frontend)
    return plan, info, php, services, exts, frontend


def _render_report(plan, info, php, services, exts, frontend) -> None:
    _print_header("Dock Pilot - Scan Report")
    _print_kv("Project", plan.project_name)
    _print_kv("Path", plan.project_path)
    _print_kv("Laravel", plan.laravel_version or ("detected (version unknown)" if plan.is_laravel else "NOT DETECTED"))
    _print_kv("PHP", f"{plan.php_version} ({php.source})")
    _print_kv("Runtime", plan.runtime)
    _print_kv("Web server", plan.web_server)
    _print_kv("Base OS", plan.php_base_os)
    _print_kv("DB driver", plan.db_driver)
    _print_kv("Frontend", f"{plan.bundler} ({plan.package_manager}, node {plan.node_version})" if plan.has_node else plan.bundler)
    _print_kv("Memory budget", f"{plan.memory_budget_mb} MB")

    _print_header("Decisions")
    for d in plan.decisions:
        print(f"  - {_bold(d['decision'])}: {d['reason']}")

    if plan.warnings:
        _print_header("Warnings")
        for w in plan.warnings:
            print(f"  {_yellow('!')} {w}")

    _print_header("Extensions")
    print("  " + ", ".join(plan.extensions))

    _print_header("Services")
    for s in plan.enabled_services():
        port = f":{s.port}" if s.port else ""
        print(f"  - {s.name}{port}  [{s.kind}]  {s.image or 'app image'}")
        if s.reason:
            print(f"      {s.reason}")


def cmd_scan(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    try:
        cfg.assert_valid()
    except ConfigError as e:
        _eprint(_red(f"Configuration error: {e}"))
        return EXIT_VALIDATION

    plan, info, php, services, exts, frontend = _build_plan(cfg)
    _render_report(plan, info, php, services, exts, frontend)

    if not plan.is_laravel:
        _eprint(_red("\nNot a Laravel project (no artisan / laravel/framework detected). Use --path to point at a Laravel app."))
        return EXIT_NOT_LARAVEL
    return EXIT_OK


def cmd_generate(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    try:
        cfg.assert_valid()
    except ConfigError as e:
        _eprint(_red(f"Configuration error: {e}"))
        return EXIT_VALIDATION

    plan, info, php, services, exts, frontend = _build_plan(cfg)
    _render_report(plan, info, php, services, exts, frontend)

    if not plan.is_laravel:
        _eprint(_red("\nNot a Laravel project. Refusing to generate."))
        return EXIT_NOT_LARAVEL

    # Confirm overwrite in interactive mode
    interactive = not cfg.no_interactive and sys.stdin.isatty() and not cfg.dry_run
    if interactive:
        try:
            import questionary
            proceed = questionary.confirm("Generate Dock Pilot files in this project?", default=True).ask()
            if not proceed:
                print("Cancelled.")
                return EXIT_OK
        except Exception:
            pass

    results = generate(plan, cfg.project_path)

    _print_header("Generation Results")
    for r in results:
        mark = {
            "created": _green("+"),
            "updated": _yellow("~"),
            "unchanged": " ",
            "would-create": _cyan("+"),
            "would-update": _cyan("~"),
        }.get(r.action, "?")
        extra = f" (backup: {r.backup_path})" if r.backup_path else ""
        print(f"  {mark} {r.action:14} {r.path}{extra}")

    if cfg.dry_run:
        _print_header("Dry-run diffs")
        for r in results:
            if r.diff:
                print(r.diff)

    _print_header("Next steps")
    print("  1. cp .env.docker.example .env.docker")
    print("  2. docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile dev up --build -d")
    print("  3. docker compose exec app php artisan key:generate --show  # paste into .env.docker")
    print(f"  4. Open http://localhost:{plan.app_port}")
    return EXIT_OK


def _run_cmd(cmd: list[str]) -> tuple[int, str]:
    import subprocess
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, shell=False)
        out = (p.stdout or "") + (p.stderr or "")
        return p.returncode, out.strip()
    except Exception as e:
        return 127, str(e)


def cmd_doctor(args: argparse.Namespace) -> int:
    _print_header("Dock Pilot Doctor")
    ok = True

    code, out = _run_cmd(["docker", "--version"])
    if code == 0:
        print(f"  {_green('OK')} docker: {out.splitlines()[0]}")
    else:
        print(f"  {_red('MISS')} docker not found")
        ok = False

    code2, out2 = _run_cmd(["docker", "compose", "version"])
    if code2 == 0:
        print(f"  {_green('OK')} docker compose: {out2.splitlines()[0]}")
    else:
        # try docker-compose
        code3, out3 = _run_cmd(["docker-compose", "--version"])
        if code3 == 0:
            print(f"  {_yellow('OK')} docker-compose (v1): {out3.splitlines()[0]}")
        else:
            print(f"  {_red('MISS')} docker compose not found")
            ok = False

    code, out = _run_cmd(["docker", "info"])
    if code == 0:
        print(f"  {_green('OK')} docker daemon reachable")
    else:
        print(f"  {_red('MISS')} docker daemon not reachable (is Docker Desktop running?)")
        ok = False

    # port check
    project_path = os.path.abspath(getattr(args, "path", None) or ".")
    for name in ("Dockerfile", "docker-compose.yml", ".env.docker"):
        p = os.path.join(project_path, name)
        if os.path.exists(p):
            print(f"  {_yellow('!')} {name} already exists (generate will back up before overwrite)")
        else:
            print(f"  {_green('OK')} {name} not present")

    return EXIT_OK if ok else EXIT_DOCKER_MISSING


def cmd_verify(args: argparse.Namespace) -> int:
    cfg = _load_config(args)
    _print_header("Dock Pilot Verify")
    compose_file = os.path.join(cfg.project_path, "docker-compose.yml")
    if not os.path.exists(compose_file):
        _eprint(_red("docker-compose.yml not found. Run `dockpilot generate` first."))
        return EXIT_VALIDATION

    code, out = _run_cmd(["docker", "compose", "-f", compose_file, "config", "-q"])
    if code == 0:
        print(f"  {_green('OK')} docker compose config is valid")
    else:
        print(f"  {_red('FAIL')} docker compose config invalid:\n{out}")
        return EXIT_VALIDATION

    if getattr(args, "smoke", False):
        print(f"  {_cyan('..')} smoke boot requested (build+up+health) - this may take a while")
        # minimal smoke: up -d, curl health, down
        code, out = _run_cmd(["docker", "compose", "-f", compose_file, "up", "-d", "--build"])
        if code != 0:
            print(_red(f"  FAIL build/up: {out}"))
            return EXIT_VALIDATION
        # health check
        import time
        import urllib.request
        health_url = f"http://localhost:{cfg.app_port}/up"
        healthy = False
        for _ in range(30):
            try:
                with urllib.request.urlopen(health_url, timeout=3) as r:
                    if 200 <= r.status < 400:
                        healthy = True
                        break
            except Exception:
                time.sleep(3)
        _run_cmd(["docker", "compose", "-f", compose_file, "down", "-v", "--remove-orphans"])
        if healthy:
            print(f"  {_green('OK')} smoke boot healthy at {health_url}")
        else:
            print(f"  {_red('FAIL')} health endpoint did not become ready: {health_url}")
            return EXIT_VALIDATION

    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="dockpilot", description="Dock Pilot - intelligent Docker generator for Laravel projects.")
    sub = p.add_subparsers(dest="command")

    def add_common(sp):
        sp.add_argument("--path", "-p", default=".", help="Laravel project path")
        sp.add_argument("--config", "-c", default=None, help="Config env file (dockpilot.env / wizard.env)")
        sp.add_argument("--runtime", choices=["fpm", "frankenphp", "octane"], default=None)
        sp.add_argument("--profile", choices=["dev", "production"], default=None)
        sp.add_argument("--base-image", choices=["bookworm", "alpine", "debian", "ubuntu"], default=None)
        sp.add_argument("--php", default=None, help="PHP version override (e.g. 8.3)")
        sp.add_argument("--memory-budget", type=int, default=None, help="Memory budget in MB (default 2048)")
        sp.add_argument("--app-port", type=int, default=None, help="Host app port (default 8000)")
        sp.add_argument("--force-eol", action="store_true", help="Allow EOL PHP in production")
        sp.add_argument("--generate-ci", action="store_true", help="Generate CI workflow")

    sp_scan = sub.add_parser("scan", help="Analyze project and print intelligence report")
    add_common(sp_scan)
    # Accepted for CLI compatibility; scan is always non-interactive.
    sp_scan.add_argument("--no-interactive", action="store_true", help="Accepted for compatibility (scan never prompts)")
    sp_scan.set_defaults(func=cmd_scan)

    sp_gen = sub.add_parser("generate", help="Generate Docker files")
    add_common(sp_gen)
    sp_gen.add_argument("--dry-run", action="store_true", help="Show diffs, write nothing")
    sp_gen.add_argument("--no-interactive", action="store_true", help="Non-interactive mode")
    sp_gen.set_defaults(func=cmd_generate)

    sp_doc = sub.add_parser("doctor", help="Check Docker availability and common issues")
    sp_doc.add_argument("--path", "-p", default=".")
    sp_doc.set_defaults(func=cmd_doctor)

    sp_ver = sub.add_parser("verify", help="Validate generated compose (and optional smoke boot)")
    sp_ver.add_argument("--path", "-p", default=".")
    sp_ver.add_argument("--config", "-c", default=None)
    sp_ver.add_argument("--app-port", type=int, default=None)
    sp_ver.add_argument("--smoke", action="store_true", help="Build, boot, curl health, teardown")
    sp_ver.set_defaults(func=cmd_verify)

    return p


def main(argv: list[str] | None = None) -> int:
    # show deprecation warnings once
    warnings.simplefilter("default", DeprecationWarning)
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        parser.print_help()
        return EXIT_OK
    try:
        return int(args.func(args) or EXIT_OK)
    except ConfigError as e:
        _eprint(_red(f"Configuration error: {e}"))
        return EXIT_VALIDATION
    except KeyboardInterrupt:
        _eprint("\nCancelled.")
        return EXIT_VALIDATION


if __name__ == "__main__":
    raise SystemExit(main())
