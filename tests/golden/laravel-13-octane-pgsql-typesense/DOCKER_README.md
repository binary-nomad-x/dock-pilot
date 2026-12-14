# Dock Pilot - Docker Setup

Generated for **octane-typesense-app** (Laravel 13.x).

## What was generated

- `Dockerfile` (multi-stage: vendor, assets, runtime; dev/prod targets)
- `docker-compose.yml` (prod-safe base)
- `docker-compose.dev.yml` (dev overrides: bind mounts, xdebug, vite)
- `docker/nginx.conf` (Nginx for php-fpm)
- `docker/php.ini`, `docker/www.conf`, `docker/xdebug.ini`
- `docker/entrypoint.sh`
- `.env.docker.example` (placeholders only; no secrets)
- `AGENTS.md` + `docs/ai-context/` (AI context layer / infrastructure memory)
- `Makefile`
- `.dockerignore`
- `.gitattributes`

## Decisions (with reasons)

| Decision | Reason |
|---|---|
| PHP 8.3 | Used PHP 8.3 from composer.lock platform.php=8.3.0 (resolved platform pin takes precedence over package constraints). |
| Base image bookworm | Overrode base to bookworm because glibc compatibility is required: Prisma query engine binaries are validated against glibc by default. |
| PHP image php:8.3-fpm-bookworm | Selected php:8.3-fpm-bookworm for runtime=fpm and base=bookworm. |
| Runtime | Runtime 'fpm' selected (default/safest): php-fpm + nginx sidecar. |
| Runtime | laravel/octane is present in dependencies; you can opt into --runtime=octane for worker mode (not auto-selected). |
| Detected stack signals | UUIDv7-capable identifier library detected (ramsey/uuid or symfony/uid); Prisma (JS ORM) detected; Tailwind CSS v4 detected; Vite asset pipeline detected. |
| Extensions (8) | Selected: ctype, filter, mbstring, pcntl, pdo, pdo_pgsql, session, tokenizer. |
| Services | Read service selectors from .env.example (no secret values copied). |
| Services | DB_CONNECTION=pgsql detected; will generate pgsql service (postgres:17-alpine) with healthcheck. |
| Services | QUEUE_CONNECTION=database detected; queue worker service will be generated (queue:work). |
| Services | Scheduler service will run `php artisan schedule:work` (preferred over cron in container). |
| Services | MAIL_MAILER=log; no Mailpit container needed. |
| Services | Scout/Typesense detected; Typesense service will be generated. |
| Services | DB_HOST=127.0.0.1 detected; in Docker it should be the DB service name (e.g. 'db'). .env.docker.example will show this. |
| Frontend | Bundler=vite, package_manager=pnpm, node=22. |
| Frontend | Prisma schema detected; Prisma client generation will run in the Node asset stage. |
| Frontend | Vite detected (package.json/vite config); will build assets with a Node stage. |
| Frontend | Prisma dependency detected; keeping Node tooling for `prisma generate` during build. |
| Frontend | Tailwind CSS v4 (@tailwindcss/vite) detected; Vite build stage will emit hashed CSS. |
| Frontend | pnpm-lock.yaml detected; using pnpm via corepack. |
| Frontend | No Node version pin found; defaulting to Node 22 LTS. |

## Services / Ports

| Service | Image | Host Port | Notes |
|---|---|---:|---|
| app | php:8.3-fpm-bookworm | - | PHP application container. |
| web | nginx:1.27-alpine | 8000 | Nginx web server sidecar for php-fpm. |
| db | postgres:17-alpine | 5432 | DB_CONNECTION=pgsql detected; will generate pgsql service (postgres:17-alpine) with healthcheck. |
| worker | php:8.3-fpm-bookworm | - | QUEUE_CONNECTION=database detected; queue worker service will be generated (queue:work). |
| scheduler | php:8.3-fpm-bookworm | - | Laravel scheduler (schedule:work). |
| typesense | typesense/typesense:27.1 | 8108 | Typesense search engine for Scout. |

## Memory budget (2048 MB)

| Component | MB | Note |
|---|---:|---|
| PHP-FPM pool | 1024 | pm=dynamic, max_children=16, avg_proc=64MB |
| app | 0 | tuned |
| nginx | 32 | tuned |
| pgsql | 256 | shared_buffers/work_mem tuned modestly |
| worker | 128 | tuned |
| scheduler | 64 | tuned |
| **Estimated total** | **1504** | Must stay <= 2048MB |

Estimated CPU: **1.0 vCPU** across the stack (guidance, not a hard container limit).

| Service | vCPU |
|---|---:|
| app | 0.1
| nginx | 0.1
| pgsql | 0.5
| worker | 0.25
| scheduler | 0.05

## First-run (dev)

1. Copy env: `cp .env.docker.example .env.docker`
2. Generate key: `docker compose -f docker-compose.yml -f docker-compose.dev.yml run --rm app php artisan key:generate --show` and paste into `.env.docker` as `APP_KEY=...`
3. Start: `docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile dev up --build -d`
4. Open: http://localhost:8000

Windows (PowerShell, no make required): use the same `docker compose ...` commands shown above.

## Production checklist

- [ ] Set real secrets in `.env.docker` (never commit it).
- [ ] Set `APP_ENV=production`, `APP_DEBUG=false`.
- [ ] Ensure `APP_KEY` is set.
- [ ] Use TLS termination (reverse proxy / load balancer). Enable HSTS in `docker/nginx.conf` only after HTTPS works.
- [ ] Run `docker compose -f docker-compose.yml up -d --build`.
- [ ] Verify health: `curl -fsS http://localhost:8000/up`.
- [ ] Configure backups for DB volumes.
- [ ] Review worker/scheduler logs and restart policies.

## Notes

- Generated on a Windows host: scripts are LF-normalized; see `.gitattributes`. Bind mounts use forward slashes.
- AI agents should read `AGENTS.md` and `docs/ai-context/` before changing infrastructure.
- If you use Vite dev server, set `server.host`/HMR host appropriately for Docker.
- Scheduler uses `schedule:work` (no cron daemon inside container).
