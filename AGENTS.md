# AGENTS.md — Dock Pilot repository context

This is the entry point for AI agents working in the **Dock Pilot** repository. Read it before changing detection, planning, generation, templates, or docs.

## Durable context

- [docs/ai-context/infrastructure-decisions.md](docs/ai-context/infrastructure-decisions.md) — why each architectural/infrastructure choice was made
- [docs/ai-context/project-metadata.json](docs/ai-context/project-metadata.json) — machine-readable project facts and policy flags
- [docs/DECISIONS.md](docs/DECISIONS.md) — historical decision log
- [readme.md](readme.md) — user-facing CLI and generated-artifact documentation

When answering questions about this project's Docker strategy, cite these files explicitly.

## Hard rules

1. **Detection never writes.** `dock_pilot/detection/**` only reads Laravel project signals.
2. **Planning never reads disk.** `dock_pilot/planning/**` consumes already-detected inputs and returns a validated `BuildPlan`.
3. **Generation consumes only a validated `BuildPlan`.** `dock_pilot/generation/**` renders templates; it does not re-detect.
4. **Every decision carries a human-readable reason** in `BuildPlan.decisions` and in generated AI context.

## Operational policies

- Product name is **Dock Pilot**; CLI is `dockpilot`; module is `dock_pilot`; `python main.py` remains a compatibility shim.
- Preferred base is **Alpine** unless a concrete glibc requirement is detected (`sqlsrv`, Browsershot/Chromium, Prisma). User-selected Bookworm is respected.
- Install PHP extensions only from explicit evidence: Laravel core requirements, `ext-*` composer requirements, or the selected DB driver. Never infer from package names.
- Generated files must not contain real secrets. Only env keys and safe non-secret selectors are read; `.env.docker.example` is placeholder-only.
- Generated files use LF endings; `.gitattributes` enforces `*.sh text eol=lf`.
- Never write into Laravel application source directories from the generator (`app/`, `config/`, `routes/`, `resources/`, `database/`, `tests/`, `public/`) or into real `.env*` files.
- AI Context Layer (`AGENTS.md`, `docs/ai-context/*`) is written **before** Docker configuration so future runs have durable memory first.

## Useful commands

```powershell
python -m dock_pilot --help
python -m dock_pilot scan --path <laravel-app>
python -m dock_pilot generate --path <laravel-app> --dry-run --no-interactive
python -m unittest discover -s tests -p "test_*.py"
python -m pytest
ruff check .
```

Docker smoke/integration checks are optional and must skip cleanly when Docker is unavailable.

## Generated artifacts to preserve

`Dockerfile`, `docker-compose.yml`, `docker-compose.dev.yml`, `docker/*`, `.env.docker.example`, `.dockerignore`, `.gitattributes`, `Makefile`, `DOCKER_README.md`, `AGENTS.md`, `docs/ai-context/infrastructure-decisions.md`, `docs/ai-context/project-metadata.json`, and optionally `.github/workflows/docker-ci.yml`.

Keep generated `WHY:` comments in templates: they explain cache layering, permissions, health checks, and one-shot service gating.
