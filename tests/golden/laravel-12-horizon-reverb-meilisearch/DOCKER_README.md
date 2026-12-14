# Dock Pilot - Docker Setup

Generated for **realtime-search-app** (Laravel 12.x).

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
| PHP 8.4 | Chose PHP 8.4 from composer.lock constraint intersection across 5 packages (floor >= 8.2, < 8.0). |
| Base image alpine | Alpine selected (smallest official PHP image; no glibc-only dependency detected). |
| PHP image php:8.4-fpm-alpine | Selected php:8.4-fpm-alpine for runtime=fpm and base=alpine. |
| Runtime | Runtime 'fpm' selected (default/safest): php-fpm + nginx sidecar. |
| Detected stack signals | Vite asset pipeline detected. |
| Extensions (9) | Selected: ctype, filter, mbstring, pcntl, pdo, pdo_pgsql, posix, session, tokenizer. |
| Services | Read service selectors from .env.example (no secret values copied). |
| Services | DB_CONNECTION=pgsql detected; will generate pgsql service (postgres:17-alpine) with healthcheck. |
| Services | laravel/horizon detected; Redis service required and Horizon will replace queue:work. |
| Services | Redis service enabled (used by: cache, session, queue). |
| Services | Queue worker will use Horizon (horizon replaces queue:work). |
| Services | Scheduler service will run `php artisan schedule:work` (preferred over cron in container). |
| Services | MAIL_MAILER=smtp with local host detected; Mailpit service added for dev profile. |
| Services | Scout/Meilisearch detected; Meilisearch service will be generated. |
| Services | Reverb detected; reverb worker/service port will be exposed and a worker process generated. |
| Services | DB_HOST=127.0.0.1 detected; in Docker it should be the DB service name (e.g. 'db'). .env.docker.example will show this. |
| Frontend | Bundler=vite, package_manager=npm, node=22. |
| Frontend | Vite detected (package.json/vite config); will build assets with a Node stage. |
| Frontend | Using npm (package-lock.json detected). |
| Frontend | No Node version pin found; defaulting to Node 22 LTS. |

## Services / Ports

| Service | Image | Host Port | Notes |
|---|---|---:|---|
| app | php:8.4-fpm-alpine | - | PHP application container. |
| web | nginx:1.27-alpine | 8000 | Nginx web server sidecar for php-fpm. |
| db | postgres:17-alpine | 5432 | DB_CONNECTION=pgsql detected; will generate pgsql service (postgres:17-alpine) with healthcheck. |
| redis | redis:7-alpine | 6379 | laravel/horizon detected; Redis service required and Horizon will replace queue:work. |
| worker | php:8.4-fpm-alpine | - | Horizon queue manager (replaces queue:work). |
| scheduler | php:8.4-fpm-alpine | - | Laravel scheduler (schedule:work). |
| mailpit | axllent/mailpit:latest | 8025 | Mailpit for local email capture (dev profile). |
| meilisearch | getmeili/meilisearch:v1.12 | 7700 | Meilisearch search engine for Scout. |
| reverb | php:8.4-fpm-alpine | 8080 | Laravel Reverb websocket server. |

## Memory budget (2048 MB)

| Component | MB | Note |
|---|---:|---|
| PHP-FPM pool | 1024 | pm=dynamic, max_children=16, avg_proc=64MB |
| app | 0 | tuned |
| nginx | 32 | tuned |
| pgsql | 256 | shared_buffers/work_mem tuned modestly |
| redis | 64 | maxmemory set; eviction allkeys-lru (dev) / noeviction (prod) |
| horizon | 128 | tuned |
| scheduler | 64 | tuned |
| reverb | 64 | tuned |
| **Estimated total** | **1632** | Must stay <= 2048MB |

Estimated CPU: **1.25 vCPU** across the stack (guidance, not a hard container limit).

| Service | vCPU |
|---|---:|
| app | 0.1
| nginx | 0.1
| pgsql | 0.5
| redis | 0.1
| horizon | 0.25
| scheduler | 0.05
| reverb | 0.15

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
