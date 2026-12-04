# Current State (P1 audit)

Audit date: 2026-12-05. Repo: `smart-docker-wizard-py` (`binary-nomad-x/smart-docker-wizard` origin naming). Working tree was clean at `345a3e6` before this refactor.

## What exists

- **Entry point**: `main.py` (Click). Options: `--path/-p`, `--env-file/-e` (default `wizard.env`), `--interactive/--no-interactive`. Flow: docker-running check -> `ProjectAnalyzer.scan()` -> if `wizard.env` exists load via `EnvWizard` else interactive `InteractiveWizard` -> `DockerGenerator.generate_all()` -> optional post-generation build/up/setup prompts.
- **`core/analyzer.py`**: single `ProjectAnalyzer`. Detects Laravel by `artisan` presence; guesses Laravel version from `composer.json` `laravel/framework` constraint only (11/10/9). Reads PHP version from `composer.json` `require.php` only (string contains 8.4/8.3/8.1/8.0 else defaults to 8.2) — no `composer.lock` intersection, no platform pin, no `.php-version`/`.tool-versions`. Parses `.env` with regex for DB/app/redis/queue/meilisearch. Infers extensions from DB driver + a few package name substrings (`image`, `zip`, redis). Detects node via `package.json` and Vite vs Mix by dep name. No frontend package-manager detection, no Node version.
- **`core/interactive.py`**: Questionary wizard. Chooses base image (alpine/debian/ubuntu) with static size estimates and local-image cache check, services (db/redis/mailpit/meilisearch/nginx), features (makefile/cicd/healthchecks/volumes), build options (platform, cache, production). Confirms then returns merged config.
- **`core/env_wizard.py`**: Loads `wizard.env` via `python-dotenv`, maps `DOCKER_*` keys to config, parses booleans and comma-separated `DOCKER_SERVICES`. No legacy-name support.
- **`core/generator.py`**: Jinja2 `Environment` (no `StrictUndefined`, no autoescape needed but undefineds silently empty). Renders `dockerfile.j2`, `docker-compose.j2`, `nginx.conf.j2`, optional `Makefile.j2`, optional `.github/workflows/laravel.yml`, and writes a hardcoded `.dockerignore`. Writes with OS line endings (CRLF on Windows) — dangerous for shell entrypoints/scripts. Overwrites existing files with no backup, no dry-run, no diff.
- **`core/utils.py`**: ANSI color print helpers, OS detection, docker image/list/running checks (`subprocess`), line-ending helper.
- **Templates** (`templates/*.j2`): functional but naive.
  - `dockerfile.j2`: single-stage `php:<ver>-fpm-<base>`. Installs a fixed extension set (not driven by detected list), plus redis via pecl unconditionally. Copies full context, runs as root, no multi-stage vendor/assets, no non-root `USER`, no tini/PID1, no dev/prod target, no Xdebug, no `docker-php-extension-installer`, composer from `composer:latest`. Opcache tuned for prod-ish but `revalidate_freq=2` (not dev/prod split). Healthcheck `php-fpm -t` only.
  - `docker-compose.j2`: includes obsolete `version: '3.8'`. Services: app/nginx/db/redis/mailpit/meilisearch. No profiles, no init/one-shot migration container, no worker/scheduler, no `depends_on: condition: service_healthy`, no restart/logging/resource limits by profile, no env_file/.env.docker.example, secrets inlined (passwords). DB healthcheck embeds password in command. Redis has no memory policy. Bind-mounts code always (no prod variant). `cache_from` references undefined `project_name`. Volumes include `composer_cache` mounted over `/var/www/html/vendor` (breaks image-built vendor) and `npm_cache` unused.
  - `nginx.conf.j2`: basic Laravel FPM proxy + gzip + a few headers. Missing deny dotfiles (except .ht/.env), no /build immutable caching, no real-IP/proxy handling, no HSTS note, `client_max_body_size` fixed at 100M (not synced to PHP).
  - `Makefile.j2`: useful targets but uses `docker-compose` (v1) and bash-only; no Windows/PowerShell fallback. `backup/restore` reference undefined `db_user/db_password/db_name` in template context (generator doesn't pass them).
  - `github-ci.yml.j2`: basic test + docker build/push. No hadolint, no compose boot/health curl, no PHP matrix from plan.
- **`tests/test_analyzer.py`**: 5 unit tests covering Laravel detection, PHP version, DB driver, redis, extensions. Uses temp dir fixtures. No coverage for lock parsing, services, frontend, planning, generation, or golden files.
- **`wizard.sample.env`**: flat `DOCKER_*` keys. No memory budget, runtime, profile, or node options.
- **`readme.md`**: branded "Smart Docker Wizard", references `binary-nomad-x/smart-docker-wizard`, Mermaid diagram of old flow. Claims Laravel 8-11 / PHP 8.0-8.4.

## What works
- Basic interactive and env-driven generation for a simple Laravel+MySQL project.
- PHP version sniff (coarse), DB driver detection, redis/mailpit toggles.
- Dockerfile/nginx/compose/Makefile render and write.
- Existing analyzer tests pass (small surface).

## What is naive / broken / risky
- **Detection**: no composer.lock PHP intersection (misses Symfony 8 => PHP 8.4 constraint); no framework-floor resolution; no `.php-version`/platform pin; no extension mapping from lock/platform reqs or rich package heuristics (horizon/octane/scout/reverb/s3/excel/browsershot/sqlsrv/intl/pcntl/posix/sockets/fileinfo/exif). No service inference from `.env.example` (reads `.env` values — leaks secret-handling boundary). No frontend lockfile/node-version detection. No "not a Laravel project" guard as a reusable detector result.
- **Planning**: none. Generator takes raw config dict; no validated BuildPlan, no reasons, no memory budgeting, no runtime strategy.
- **Generation correctness**: compose v1 key + v1 command style; no health-gated depends_on; passwords inline; no init/migrate/worker/scheduler; broken vendor volume mount; nginx/app bind-mounted in "prod" mode; missing worker/scheduler/reverb/search/minio services; no .env.docker.example; no deterministic/idempotent guarantees. Dockerfile not multi-stage, not cache-efficient, wrong ownership model, no xdebug split, no mlocati installer, no node asset stage.
- **Safety**: overwrites without backup/confirm; CRLF line endings on Windows; no StrictUndefined; reads `.env` (secrets) rather than preferring `.env.example` keys.
- **UX/CLI**: single command only (no scan/generate/doctor/verify), no dry-run, no rich report, no exit-code contract, no legacy `wizard.env` deprecation warning.
- **Testing/packaging**: no pyproject/console entry point, no ruff config, no golden/fixture matrix, no verification commands.
- **Naming**: "Smart Docker Wizard" / `main.py` / `core` package / `wizard.env` throughout.

## Preservation notes
- Keep `python main.py` working as a thin shim.
- Keep env-driven non-interactive flow working (with legacy `wizard.env` read + deprecation warning).
- Keep Python compatibility >=3.10 (bumped deliberately; see DECISIONS) — 3.8 is EOL and the new dataclass/`|`-union-heavy architecture is clearer; documented in DECISIONS.
- Existing tests remain runnable; will be migrated/extended, not discarded without cause.
