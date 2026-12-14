# Decisions

Conservative / explicit choices made during the Dock Pilot refactor.

- **Python floor bumped to 3.10 (from 3.8).** Rationale: 3.8 is EOL; the new architecture uses dataclasses, `X | Y` unions, `match`-free but typed code, and `tomllib` is not required (we avoid it for 3.10). `python main.py` shim remains. Documented here per mission instructions.
- **Legacy config compatibility:** `dockpilot.env` is canonical; if missing, loader reads `wizard.env` and emits a deprecation warning. `dockpilot.sample.env` is canonical; `wizard.sample.env` remains only as a deprecated redirect note.
- **Default runtime:** `fpm` (nginx+php-fpm). Octane only recommended when `laravel/octane` is already present; never forced.
- **Alpine default (supersedes earlier bookworm default):** per the active agent role, prefer Alpine for smallest images. Planner automatically overrides to `bookworm` when glibc-required dependencies are detected (`sqlsrv`, `pdo_sqlsrv`, Chromium/Browsershot, Octane+Alpine edge cases). User-selected `bookworm` is always respected. Rationale logged here to resolve the conflict with the earlier mission's conservative default.
- **EOL PHP:** refused for `--profile=production` unless `--force-eol`; warning printed otherwise.
- **Secret handling:** only `.env.example` (preferred) / `.env` KEYS are read for inference; values are never copied into generated artifacts or logs.
- **Windows dev host:** generated files use LF (`\n`) line endings; `.gitattributes` emitted for `*.sh text eol=lf`.
- **Compose command:** generated docs/Makefile prefer `docker compose` (v2); Makefile also documents v1 fallback note where relevant.
- **Octane base image:** Octane uses FrankenPHP but does not itself force Bookworm. Only concrete glibc evidence (`sqlsrv`, Browsershot/Chromium, Prisma) overrides Alpine; this keeps the Laravel 13 Octane fixture Alpine-first.
- **Zero-hallucination extensions:** only `ext-*` requirements from Laravel core, composer.json/lock, or the explicitly selected DB driver are installed. Package names are never used to infer extensions (`predis/predis` does not imply `ext-redis`).
- **Image tag verification:** Docker Hub tags used by generated files were checked on 2026-12-14 and are active. Upstream `minio/minio` no longer exists on Docker Hub, so the generated stack uses the verified `rancher/mirrored-minio-minio:RELEASE.2023-07-07T07-13-57Z` tag plus a verified `rancher/mirrored-minio-mc` one-shot bucket initializer.
- **Secret placeholders:** the default DB password fallback is the literal `change-me`, and generated `.env.docker.example` uses placeholders only. No real-looking secret is emitted into generated artifacts.
- **AI Context Layer order:** `AGENTS.md`, `docs/ai-context/infrastructure-decisions.md`, and `docs/ai-context/project-metadata.json` are written before Docker configuration so durable decision memory is initialized first. The repository also keeps its own copies of these files.
- **Health checks vs one-shot services:** long-running services get healthchecks; `init` and `minio-init` are gated with `service_completed_successfully` instead of fake health probes.
