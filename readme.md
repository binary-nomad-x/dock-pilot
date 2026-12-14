# Dock Pilot

[![Laravel 8-13](https://img.shields.io/badge/Laravel-8--13-FF2D20?logo=laravel&logoColor=white)](https://laravel.com)
[![PHP 8.0-8.5](https://img.shields.io/badge/PHP-8.0--8.5-777BB4?logo=php&logoColor=white)](https://www.php.net/)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Dock Pilot** is an intelligent Docker environment generator for Laravel projects. It detects your real project stack, builds an explicit execution plan, and generates a production-leaning Docker setup with a durable AI Context Layer for future runs.

- Repository: https://github.com/binary-nomad-x/dock-pilot
- CLI: `dockpilot`
- Python module: `dock_pilot`
- Compatibility shim: `python main.py` (legacy entry point; maps to the new CLI)

## What it does

Dock Pilot follows a strict pipeline so generated infrastructure is explainable and repeatable:

```mermaid
flowchart LR
    A[Laravel project\ncomposer.lock / .env.example / pins] --> B[Detect\nread-only]
    B --> C[Plan\npure decisions]
    M[(AI Context Layer\nAGENTS.md + docs/ai-context/*\ndurable memory)] -. feeds future runs .-> B
    C --> D[Generate\nvalidated BuildPlan only]
    D --> E[Artifacts\nDocker + docs + AI context]
    E --> F[Verify / Doctor\ncompose config, Docker checks, optional smoke]
    E -. written back .-> M
```

The AI Context Layer (`AGENTS.md`, `docs/ai-context/infrastructure-decisions.md`, `docs/ai-context/project-metadata.json`) is generated with the Docker files so future AI/human runs can see *what* was detected and *why*.

## The four hard rules

These boundaries are enforced by the architecture (and reflected in code/tests):

1. **Detection never writes.** Detectors read project signals (`composer.json`/lock, env keys, pins, frontend files) and return facts only.
2. **Planning never reads disk.** The planner consumes detection/config inputs and produces a validated `BuildPlan` with decisions, warnings, and reasons.
3. **Generation consumes only a validated `BuildPlan`.** Renderers/templates write from the plan/context; generation does not re-detect or guess.
4. **Every decision has a reason.** The plan records decision reasons, and the generated AI context/docs carry the decision trail forward.

## Feature detection

Dock Pilot detects common Laravel stack signals (without copying secret values):

| Area | Detected signals |
|---|---|
| Laravel / PHP | Laravel 8–13, PHP 8.0–8.5 (pins, `config.platform.php`, composer constraints/lock, framework floor, EOL guard) |
| Databases | MySQL, MariaDB, PostgreSQL, SQLite, SQL Server (`pdo_sqlsrv`/`sqlsrv`) |
| Cache / queue | Redis, Horizon, queue workers, scheduler (`schedule:work`) |
| Realtime / search / storage | Reverb, Meilisearch, Typesense, MinIO (S3/local-dev flow) |
| Frontend / build | Vite, Laravel Mix, Tailwind v4, Node package manager/Node version signals, Prisma |
| Runtime / hosting | `fpm`, `frankenphp`, `octane` selection; shared-hosting-safe profile (no privileged sidecars) |
| Other | UUIDv7-capable packages (`ramsey/uuid`, `symfony/uid`), Browsershot/Chromium PDF stacks |

## Image policy (Alpine-first, glibc-aware)

- **Default:** prefer **Alpine** for the smallest official PHP image when no glibc-only dependency is detected.
- **Auto-override to Debian Bookworm:** the planner switches to `bookworm` when glibc compatibility is required (SQL Server `sqlsrv`/`pdo_sqlsrv`, Browsershot/Chromium stacks, or Prisma query engines). Octane itself stays on Alpine unless one of these concrete edge cases is present.
- **User override respected:** an explicit Bookworm/Debian selection is kept.
- **Transparency:** overrides/conflicts are recorded as plan decisions/warnings and written to the generated AI context. The project decision log lives in [`docs/DECISIONS.md`](docs/DECISIONS.md) (project-maintained; do not treat it as generated output).

## Zero-hallucination extension policy

Dock Pilot installs PHP extensions only when they are explicitly required by evidence:

- `laravel/framework`'s own `ext-*` requirements (from `composer.lock`, else the upstream requirement for that Laravel major).
- `ext-*` requirements from the project's `composer.json` / `composer.lock` packages.
- Extensions required by the explicitly selected database driver.

It never guesses an extension from a package name (for example, `predis/predis` does **not** imply `ext-redis`). Extension choices and human-readable reasons are included in the plan/report and AI context.

## CLI

Install editable (recommended):

```powershell
python -m pip install -e .
dockpilot --help
```

Compatibility shim (no console script required):

```powershell
python main.py --help
```

### Commands

| Command | Purpose |
|---|---|
| `dockpilot scan --path <laravel-app>` | Detect + plan only. Prints an intelligence report (no files written). |
| `dockpilot generate --path <laravel-app>` | Detect + plan + generate Docker/AI-context artifacts. |
| `dockpilot doctor --path <laravel-app>` | Check Docker CLI/Compose/daemon availability and common local issues. |
| `dockpilot verify --path <laravel-app> [--smoke]` | Validate generated compose config; optional smoke boot. |

### Common options

`scan` / `generate`:

```text
--path, -p            Laravel project path (default: .)
--config, -c          Config env file (dockpilot.env / wizard.env)
--runtime             fpm | frankenphp | octane
--profile             dev | production
--base-image          bookworm | alpine | debian | ubuntu
--php                 PHP version override (e.g. 8.3)
--memory-budget       Memory budget in MB (default: 2048)
--app-port            Host app port (default: 8000)
--force-eol           Allow EOL PHP in production (not recommended)
--generate-ci         Generate CI workflow
```

`generate` only:

```text
--dry-run             Show diffs, write nothing
--no-interactive      Non-interactive mode
```

`verify`:

```text
--path, -p            Project path
--config, -c          Config env file
--app-port            Host app port
--smoke               Build, boot, curl health endpoint, teardown
```

### Exit codes

| Code | Meaning |
|---:|---|
| `0` | Success / help / user-cancelled no-op |
| `1` | Validation/configuration error |
| `2` | Not a Laravel project (scan/generate safety refusal) |
| `3` | Docker/Compose/daemon missing (doctor) |

## Quick start (Windows PowerShell)

```powershell
# 1) Install Dock Pilot
python -m pip install -e .

# 2) Scan a Laravel project (read-only)
dockpilot scan --path C:\path\to\laravel-app

# 3) Generate Docker files (review prompts/output)
dockpilot generate --path C:\path\to\laravel-app

# 4) Prepare runtime env (generated placeholders only)
Set-Location C:\path\to\laravel-app
Copy-Item .env.docker.example .env.docker

# 5) Start dev stack
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile dev up --build -d

# 6) Create app key (paste into .env.docker as instructed by your workflow)
docker compose exec app php artisan key:generate --show
```

Compatibility fallback:

```powershell
python main.py --path C:\path\to\laravel-app --no-interactive
```

The legacy shim accepts old-style flags such as `--env-file wizard.env` and forwards them to the new CLI.

## Environment configuration

Config loading is safe-key only (no project secret values are copied):

- **Canonical config:** `dockpilot.env`
- **Legacy config (deprecated):** `wizard.env` (loaded with a deprecation warning when canonical file is missing)
- **Sample:** [`dockpilot.sample.env`](dockpilot.sample.env)
- **Legacy sample:** [`wizard.sample.env`](wizard.sample.env) (deprecated)

Supported canonical keys include `DOCKPILOT_BASE_IMAGE`, `DOCKPILOT_PHP_VERSION`, `DOCKPILOT_RUNTIME`, `DOCKPILOT_PROFILE`, `DOCKPILOT_DB_*`, `DOCKPILOT_MEMORY_BUDGET_MB`, `DOCKPILOT_APP_PORT`, `DOCKPILOT_SERVICES`, `DOCKPILOT_GENERATE_MAKEFILE`, `DOCKPILOT_GENERATE_CI`, and `DOCKPILOT_FORCE_EOL`. Legacy `DOCKER_*` keys are accepted for compatibility.

Detection reads `.env.example` keys/selectors first (preferred) and falls back to `.env` key names/selectors when needed; secret values are not copied into generated artifacts or logs.

## Generated artifacts

A typical generation writes (depending on plan/options):

- `Dockerfile` (multi-stage; runtime-focused)
- `docker-compose.yml` and `docker-compose.dev.yml`
- `docker/nginx.conf`, `docker/php.ini`, `docker/www.conf`, `docker/xdebug.ini`, `docker/entrypoint.sh`
- `.env.docker.example` (placeholders only)
- `.dockerignore`, `.gitattributes` (LF enforcement for shell/scripts)
- `Makefile` (with help target; when enabled)
- `.github/workflows/docker-ci.yml` (when enabled)
- `DOCKER_README.md` (runbook, including RAM/CPU estimates)
- `AGENTS.md` (AI entry point)
- `docs/ai-context/infrastructure-decisions.md` (decision trail / durable memory)
- `docs/ai-context/project-metadata.json` (machine-readable metadata; keys only)

Generated files include inline `WHY:` comments for cache layering, permissions, health probes, and one-shot services; the generated `make help` is self-documenting; `DOCKER_README.md` reports estimated RAM and CPU. Healthchecks are emitted for long-running services, while one-shot `init`/`minio-init` services are gated with `service_completed_successfully`. Windows hosts get LF endings via the writer and `.gitattributes`.

## Testing / validation

The project includes Python tests and lint config (see [`pyproject.toml`](pyproject.toml)):

```powershell
python -m unittest
# or
python -m pytest
# lint
ruff check .
```

Docker integration/smoke checks are environment-dependent and may be skipped when Docker is unavailable. This README does not claim test commands were executed in this environment.

## Project docs

- [`docs/DECISIONS.md`](docs/DECISIONS.md) — project decisions and rationale
- [`docs/CURRENT_STATE.md`](docs/CURRENT_STATE.md) — repository audit/state notes
- [`dockpilot.sample.env`](dockpilot.sample.env) — canonical config sample

## License

MIT (see [`LICENSE`](LICENSE)).
