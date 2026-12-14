"""Service inference (read-only). Reads env keys/selected non-secret selectors only."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from ..knowledge.matrix import DB_DRIVER_MAP
from .project import ProjectInfo

# Non-secret selector keys we may read values from (from .env.example or .env).
# We NEVER read/store secrets (passwords, keys, tokens).
_SAFE_SELECTOR_KEYS = {
    "DB_CONNECTION", "DB_HOST", "DB_PORT",
    "CACHE_DRIVER", "CACHE_STORE",
    "SESSION_DRIVER",
    "QUEUE_CONNECTION",
    "MAIL_MAILER", "MAIL_HOST",
    "BROADCAST_CONNECTION", "BROADCAST_DRIVER",
    "FILESYSTEM_DISK",
    "SCOUT_DRIVER", "SCOUT_QUEUE",
    "REDIS_HOST", "REDIS_CLIENT", "REDIS_PORT",
    "MEILISEARCH_HOST",
    "TYPESENSE_HOST", "TYPESENSE_API_KEY",  # host is useful; api key value will not be emitted
    "PUSHER_HOST", "PUSHER_PORT",
    "REVERB_HOST", "REVERB_PORT",
    "APP_ENV",
    "SHARED_HOSTING",
    "IS_SHARED_HOSTING",
}


@dataclass
class ServiceResult:
    db_driver: str = "mysql"
    db_port: str = "3306"
    db_host: str = "db"
    needs_db: bool = True
    needs_redis: bool = False
    needs_queue_worker: bool = False
    queue_driver: str = "sync"
    needs_scheduler: bool = True  # Laravel scheduler is common; generate by default
    needs_mailpit: bool = False
    needs_meilisearch: bool = False
    needs_typesense: bool = False
    needs_minio: bool = False
    needs_reverb: bool = False
    needs_horizon: bool = False
    search_driver: str | None = None
    storage_disk: str | None = None
    broadcast_driver: str | None = None
    cache_driver: str | None = None
    session_driver: str | None = None
    shared_hosting_safe: bool = False
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    env_selectors: dict[str, str] = field(default_factory=dict)  # safe keys only


def _read_selectors(path: str) -> dict[str, str]:
    out: dict[str, str] = {}
    if not os.path.exists(path):
        return out
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                if k in _SAFE_SELECTOR_KEYS:
                    # store value only for non-secret selectors
                    if k == "TYPESENSE_API_KEY":
                        out[k] = "(set)" if v.strip() else ""
                    else:
                        out[k] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return out


def detect_services(info: ProjectInfo, project_path: str) -> ServiceResult:
    res = ServiceResult()

    env_example = os.path.join(project_path, ".env.example")
    env_file = os.path.join(project_path, ".env")

    selectors: dict[str, str] = {}
    source = None
    if os.path.exists(env_example):
        selectors = _read_selectors(env_example)
        source = ".env.example"
    elif os.path.exists(env_file):
        selectors = _read_selectors(env_file)
        source = ".env (keys/selectors only; .env.example missing)"
    res.env_selectors = selectors
    if source:
        res.reasons.append(f"Read service selectors from {source} (no secret values copied).")

    # DB
    db_conn = (selectors.get("DB_CONNECTION") or "mysql").lower()
    if db_conn in ("pgsql", "postgres", "postgresql"):
        db_conn = "pgsql"
    if db_conn == "sqlite":
        res.db_driver = "sqlite"
        res.needs_db = False
        res.db_port = ""
        res.reasons.append("DB_CONNECTION=sqlite detected; no database container needed (use mounted sqlite file).")
    elif db_conn in DB_DRIVER_MAP:
        res.db_driver = db_conn
        meta = DB_DRIVER_MAP[db_conn]
        res.needs_db = True
        res.db_port = selectors.get("DB_PORT") or meta["port"]
        res.reasons.append(f"DB_CONNECTION={db_conn} detected; will generate {meta['service']} service ({meta['image']}) with healthcheck.")
    else:
        res.db_driver = db_conn or "mysql"
        res.needs_db = True
        res.db_port = selectors.get("DB_PORT") or "3306"
        res.warnings.append(f"Unknown DB_CONNECTION '{db_conn}'; defaulting to mysql service.")

    # Cache / session / queue
    cache = (selectors.get("CACHE_STORE") or selectors.get("CACHE_DRIVER") or "file").lower()
    session = (selectors.get("SESSION_DRIVER") or "file").lower()
    queue = (selectors.get("QUEUE_CONNECTION") or "sync").lower()
    res.cache_driver = cache
    res.session_driver = session
    res.queue_driver = queue

    uses_redis = any(v in ("redis", "phpredis") for v in (cache, session, queue))
    # also package hints
    known = {p.lower() for p in info.packages}
    for pkg in info.locked_packages:
        n = pkg.get("name")
        if isinstance(n, str):
            known.add(n.lower())
    if "laravel/horizon" in known:
        uses_redis = True
        res.needs_horizon = True
        res.reasons.append("laravel/horizon detected; Redis service required and Horizon will replace queue:work.")
    if "predis/predis" in known or "phpredis" in known:
        # package present; only force redis if also configured or horizon
        if uses_redis or "laravel/horizon" in known:
            pass
        else:
            res.reasons.append("Redis client package detected but cache/session/queue do not use redis; Redis service not added automatically.")

    res.needs_redis = uses_redis
    if uses_redis:
        reasons = []
        if cache in ("redis", "phpredis"):
            reasons.append("cache")
        if session in ("redis", "phpredis"):
            reasons.append("session")
        if queue in ("redis", "phpredis"):
            reasons.append("queue")
        if not reasons and res.needs_horizon:
            reasons.append("horizon")
        res.reasons.append(f"Redis service enabled (used by: {', '.join(reasons) or 'config'}).")

    # Queue worker
    if queue in ("redis", "database", "sqs", "beanstalkd"):
        res.needs_queue_worker = True
        if res.needs_horizon:
            res.reasons.append("Queue worker will use Horizon (horizon replaces queue:work).")
        else:
            res.reasons.append(f"QUEUE_CONNECTION={queue} detected; queue worker service will be generated (queue:work).")
    else:
        res.needs_queue_worker = False
        if queue == "sync":
            res.reasons.append("QUEUE_CONNECTION=sync; no queue worker container needed.")

    # Scheduler - default on for Laravel apps
    res.needs_scheduler = True
    res.reasons.append("Scheduler service will run `php artisan schedule:work` (preferred over cron in container).")

    # Mail
    mailer = (selectors.get("MAIL_MAILER") or "smtp").lower()
    if mailer in ("smtp", "log", "array") and (selectors.get("MAIL_HOST") in (None, "", "mailpit", "localhost", "127.0.0.1", "mailhog")):
        # local-ish mail -> mailpit in dev
        if mailer == "smtp":
            res.needs_mailpit = True
            res.reasons.append("MAIL_MAILER=smtp with local host detected; Mailpit service added for dev profile.")
        else:
            res.reasons.append(f"MAIL_MAILER={mailer}; no Mailpit container needed.")

    # Search / Scout
    scout_driver = (selectors.get("SCOUT_DRIVER") or "").lower()
    res.search_driver = scout_driver or None
    if "laravel/scout" in known or scout_driver:
        if scout_driver == "meilisearch" or (not scout_driver and "meilisearch/meilisearch-php" in known):
            res.needs_meilisearch = True
            res.search_driver = "meilisearch"
            res.reasons.append("Scout/Meilisearch detected; Meilisearch service will be generated.")
        elif scout_driver == "typesense" or "typesense/typesense-php" in known:
            res.needs_typesense = True
            res.search_driver = "typesense"
            res.reasons.append("Scout/Typesense detected; Typesense service will be generated.")
        elif scout_driver == "algolia":
            res.reasons.append("Scout driver is Algolia (SaaS); no local search container generated.")
        elif scout_driver == "database" or scout_driver == "collection":
            res.reasons.append(f"Scout driver '{scout_driver}' uses local DB/collection; no search container needed.")
        elif scout_driver:
            res.warnings.append(f"Unknown SCOUT_DRIVER '{scout_driver}'; no search container generated.")

    # Storage
    disk = (selectors.get("FILESYSTEM_DISK") or "").lower()
    res.storage_disk = disk or None
    if disk == "s3" or "league/flysystem-aws-s3-v3" in known:
        res.needs_minio = True
        res.reasons.append("S3 filesystem detected; MinIO service (dev profile) + bucket-init helper will be generated.")

    # Reverb / websockets
    broadcast = (selectors.get("BROADCAST_CONNECTION") or selectors.get("BROADCAST_DRIVER") or "").lower()
    res.broadcast_driver = broadcast or None
    if "laravel/reverb" in known or broadcast == "reverb":
        res.needs_reverb = True
        res.reasons.append("Reverb detected; reverb worker/service port will be exposed and a worker process generated.")
    if "beyondcode/laravel-websockets" in known or broadcast == "pusher":
        if not res.needs_reverb:
            res.reasons.append("Pusher/websockets config detected; no local websocket container added (use Reverb or external Pusher).")

    # DB host rewrite hint
    db_host = selectors.get("DB_HOST", "")
    if db_host and db_host not in ("db", "mysql", "pgsql", "postgres", "database", "127.0.0.1", "localhost"):
        res.warnings.append(f"DB_HOST is '{db_host}' in env; generated compose uses service name 'db' (or driver-specific). Update .env accordingly.")
    elif db_host in ("127.0.0.1", "localhost"):
        res.reasons.append(f"DB_HOST={db_host} detected; in Docker it should be the DB service name (e.g. 'db'). .env.docker.example will show this.")

    # Shared-hosting-safe profile: no DB container, no redis, local disk, sync queue.
    shared_flag = selectors.get("SHARED_HOSTING") or selectors.get("IS_SHARED_HOSTING")
    if shared_flag and str(shared_flag).lower() in ("1", "true", "yes", "on"):
        res.shared_hosting_safe = True
        res.reasons.append("Shared hosting flag detected; keeping the stack unprivileged (no root-required sidecars).")
    elif (
        res.db_driver == "sqlite"
        and not uses_redis
        and queue in ("sync", "database")
        and (res.storage_disk in (None, "local", "public"))
    ):
        res.shared_hosting_safe = True
        res.reasons.append("SQLite + local disk + sync/database queue detected; stack is shared-hosting-safe (no privileged sidecars).")

    return res
