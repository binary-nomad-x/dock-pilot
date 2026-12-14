# Dock Pilot - Docker Setup

Generated for **legacy-mix-app** (Laravel 8.x).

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
| PHP 8.4 | Chose PHP 8.4 from composer.lock constraint intersection across 3 packages (floor >= 7.3, < 8.0). |
| Base image alpine | Alpine selected (smallest official PHP image; no glibc-only dependency detected). |
| PHP image php:8.4-fpm-alpine | Selected php:8.4-fpm-alpine for runtime=fpm and base=alpine. |
| Runtime | Runtime 'fpm' selected (default/safest): php-fpm + nginx sidecar. |
| Extensions (5) | Selected: dom, mbstring, openssl, pdo, pdo_mysql. |
| Services | Read service selectors from .env.example (no secret values copied). |
| Services | DB_CONNECTION=mysql detected; will generate mysql service (mysql:8.4) with healthcheck. |
| Services | QUEUE_CONNECTION=sync; no queue worker container needed. |
| Services | Scheduler service will run `php artisan schedule:work` (preferred over cron in container). |
| Services | MAIL_MAILER=smtp with local host detected; Mailpit service added for dev profile. |
| Services | DB_HOST=127.0.0.1 detected; in Docker it should be the DB service name (e.g. 'db'). .env.docker.example will show this. |
| Frontend | Bundler=mix, package_manager=npm, node=22. |
| Frontend | Laravel Mix detected; will build assets with a Node stage (npm run production). |
| Frontend | Using npm (package-lock.json detected). |
| Frontend | No Node version pin found; defaulting to Node 22 LTS. |

## Services / Ports

| Service | Image | Host Port | Notes |
|---|---|---:|---|
| app | php:8.4-fpm-alpine | - | PHP application container. |
| web | nginx:1.27-alpine | 8000 | Nginx web server sidecar for php-fpm. |
| db | mysql:8.4 | 3306 | DB_CONNECTION=mysql detected; will generate mysql service (mysql:8.4) with healthcheck. |
| scheduler | php:8.4-fpm-alpine | - | Laravel scheduler (schedule:work). |
| mailpit | axllent/mailpit:latest | 8025 | Mailpit for local email capture (dev profile). |

## Memory budget (2048 MB)

| Component | MB | Note |
|---|---:|---|
| PHP-FPM pool | 1024 | pm=dynamic, max_children=16, avg_proc=64MB |
| app | 0 | tuned |
| nginx | 32 | tuned |
| mysql | 256 | innodb_buffer_pool_size tuned modestly |
| scheduler | 64 | tuned |
| **Estimated total** | **1376** | Must stay <= 2048MB |

Estimated CPU: **0.75 vCPU** across the stack (guidance, not a hard container limit).

| Service | vCPU |
|---|---:|
| app | 0.1
| nginx | 0.1
| mysql | 0.5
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
- [ ] Verify health: `curl -fsS http://localhost:8000/`.
- [ ] Configure backups for DB volumes.
- [ ] Review worker/scheduler logs and restart policies.

## Notes

- Generated on a Windows host: scripts are LF-normalized; see `.gitattributes`. Bind mounts use forward slashes.
- AI agents should read `AGENTS.md` and `docs/ai-context/` before changing infrastructure.
- If you use Vite dev server, set `server.host`/HMR host appropriately for Docker.
- Scheduler uses `schedule:work` (no cron daemon inside container).
