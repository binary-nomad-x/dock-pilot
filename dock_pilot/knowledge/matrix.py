"""
Dock Pilot knowledge matrix.

Pure data + small pure helpers. No disk I/O, no side effects.
This is the single source of truth for version/extension/service intelligence.
"""
from __future__ import annotations

# Laravel major version -> minimum PHP version (floor).
LARAVEL_PHP_FLOORS: dict[int, str] = {
    8: "8.0",
    9: "8.0",
    10: "8.1",
    11: "8.2",
    12: "8.2",
    13: "8.3",
}

# PHP versions Dock Pilot knows about, ordered newest-first for selection.
PHP_SUPPORTED: list[str] = ["8.5", "8.4", "8.3", "8.2", "8.1", "8.0"]

# EOL versions (no security support). Production should refuse these.
PHP_EOL: set[str] = {"8.0", "8.1"}

# Default when nothing else can be resolved (conservative, supported).
PHP_DEFAULT: str = "8.3"

# Upper bound we will recommend (current stable GA track).
REASONABLE_PHP_MAX: str = "8.4"

# Base image preference: Alpine by default unless a dependency requires glibc.
# Verified against Docker Hub on 2026-12-14: php:{8.0..8.5}-fpm-alpine and
# php:{8.3,8.4}-fpm-bookworm tags are active. See docs/DECISIONS.md.
DEFAULT_BASE_OS = "alpine"

# DB driver (from env/config) -> (composer ext, service kind, default port, healthcheck kind)
DB_DRIVER_MAP: dict[str, dict[str, str]] = {
    "mysql": {
        "ext": "pdo_mysql",
        "service": "mysql",
        "port": "3306",
        "image": "mysql:8.4",
        "health": "mysql",
    },
    "mariadb": {
        "ext": "pdo_mysql",
        "service": "mariadb",
        "port": "3306",
        "image": "mariadb:11.4",
        "health": "mysql",
    },
    "pgsql": {
        "ext": "pdo_pgsql",
        "service": "pgsql",
        "port": "5432",
        "image": "postgres:17-alpine",
        "health": "pg",
    },
    "postgres": {
        "ext": "pdo_pgsql",
        "service": "pgsql",
        "port": "5432",
        "image": "postgres:17-alpine",
        "health": "pg",
    },
    "postgresql": {
        "ext": "pdo_pgsql",
        "service": "pgsql",
        "port": "5432",
        "image": "postgres:17-alpine",
        "health": "pg",
    },
    "sqlite": {
        "ext": "pdo_sqlite",
        "service": "sqlite",
        "port": "",
        "image": "",
        "health": "none",
    },
    "sqlsrv": {
        "ext": "pdo_sqlsrv",
        "service": "sqlsrv",
        "port": "1433",
        "image": "mcr.microsoft.com/mssql/server:2022-latest",
        "health": "sqlsrv",
    },
}

# Image tags verified against Docker Hub on 2026-12-14 (active tag_status).
# MinIO removed its Docker Hub repository; the Rancher mirror tag below is active
# on Docker Hub and is used instead of an unverifiable minio/minio tag.
VERIFIED_IMAGES: dict[str, str] = {
    "composer": "composer:2",
    "node": "node:{version}-alpine",
    "nginx": "nginx:1.27-alpine",
    "php_fpm": "php:{version}-fpm-{os}",
    "frankenphp": "dunglas/frankenphp:1-php{version}-{os}",
    "mysql": "mysql:8.4",
    "mariadb": "mariadb:11.4",
    "pgsql": "postgres:17-alpine",
    "sqlsrv": "mcr.microsoft.com/mssql/server:2022-latest",
    "redis": "redis:7-alpine",
    "meilisearch": "getmeili/meilisearch:v1.12",
    "typesense": "typesense/typesense:27.1",
    "mailpit": "axllent/mailpit:latest",
    "minio": "rancher/mirrored-minio-minio:RELEASE.2023-07-07T07-13-57Z",
    "minio_init": "rancher/mirrored-minio-mc:RELEASE.2023-06-28T21-54-17Z",
}

# Explicit ext-* requirements from laravel/framework's own composer.json.
# Verified against upstream 8.x–13.x branches on 2026-12-14. `json` is built into
# PHP 8.0+, so it is documented here but filtered by the detector.
LARAVEL_CORE_EXTENSIONS_BY_MAJOR: dict[int, list[str]] = {
    8: ["json", "mbstring", "openssl"],
    9: ["ctype", "filter", "hash", "mbstring", "openssl", "session", "tokenizer"],
    10: ["ctype", "filter", "hash", "mbstring", "openssl", "session", "tokenizer"],
    11: ["ctype", "filter", "hash", "mbstring", "openssl", "session", "tokenizer"],
    12: ["ctype", "filter", "hash", "mbstring", "openssl", "session", "tokenizer"],
    13: ["ctype", "filter", "hash", "mbstring", "openssl", "session", "tokenizer"],
}

# Backward-compatible alias. Extension detection uses the per-major map above;
# this union is intentionally NOT an install list.
BASE_EXTENSIONS: list[str] = sorted({e for exts in LARAVEL_CORE_EXTENSIONS_BY_MAJOR.values() for e in exts})

# Zero-hallucination rule: no extension is inferred from a package name alone.
# This constant is kept empty for compatibility with older callers.
PACKAGE_EXTENSION_MAP: list[tuple[str, list[str], str]] = []

# Packages that imply a service/container. (package, service_key, reason)
PACKAGE_SERVICE_HINTS: list[tuple[str, str, str]] = [
    ("laravel/horizon", "redis", "Horizon uses Redis for queues/metrics."),
    ("laravel/octane", "octane", "Octane detected (runtime choice affected)."),
    ("laravel/scout", "search", "Scout detected (search driver determines service)."),
    ("laravel/reverb", "reverb", "Reverb provides websocket server."),
    ("beyondcode/laravel-websockets", "websockets", "laravel-websockets package detected."),
    ("pusher/pusher-php-server", "pusher", "Pusher SDK detected (external SaaS unless reverb used)."),
    ("league/flysystem-aws-s3-v3", "minio", "S3 storage driver detected (MinIO useful for local dev)."),
    ("spatie/laravel-pdf", "chromium", "spatie/laravel-pdf uses Chromium for PDF rendering."),
    ("spatie/browsershot", "chromium", "browsershot uses Chromium."),
    ("maatwebsite/excel", "", ""),
]

# Extensions that require system packages / special handling notes.
EXTENSION_PACKAGES: dict[str, dict[str, list[str]]] = {
    # ext -> {"apt": [...], "apk": [...], "note": ...}
    "gd": {"apt": ["libpng-dev", "libjpeg-dev", "libfreetype6-dev", "libwebp-dev"], "apk": ["libpng-dev", "libjpeg-turbo-dev", "freetype-dev", "libwebp-dev"]},
    "zip": {"apt": ["libzip-dev", "unzip"], "apk": ["libzip-dev", "unzip"]},
    "intl": {"apt": ["libicu-dev"], "apk": ["icu-dev"]},
    "pgsql": {"apt": ["libpq-dev"], "apk": ["libpq-dev"]},
    "pdo_pgsql": {"apt": ["libpq-dev"], "apk": ["libpq-dev"]},
    "pdo_mysql": {"apt": [], "apk": []},
    "mysqli": {"apt": [], "apk": []},
    "pdo_sqlite": {"apt": ["libsqlite3-dev"], "apk": ["sqlite-dev"]},
    "sqlite3": {"apt": ["libsqlite3-dev"], "apk": ["sqlite-dev"]},
    "soap": {"apt": ["libxml2-dev"], "apk": ["libxml2-dev"]},
    "xsl": {"apt": ["libxslt1-dev"], "apk": ["libxslt-dev"]},
    "ldap": {"apt": ["libldap2-dev"], "apk": ["openldap-dev"]},
    "gmp": {"apt": ["libgmp-dev"], "apk": ["gmp-dev"]},
    "imagick": {"apt": ["libmagickwand-dev"], "apk": ["imagemagick-dev"]},
    "redis": {"apt": [], "apk": []},
    "pcntl": {"apt": [], "apk": []},
    "posix": {"apt": [], "apk": []},
    "sockets": {"apt": [], "apk": []},
    "exif": {"apt": [], "apk": []},
    "bcmath": {"apt": [], "apk": []},
    "opcache": {"apt": [], "apk": []},
}


def php_major_minor(version: str) -> tuple[int, int]:
    """Parse '8.3' or '8.3.1' into (8,3)."""
    parts = version.strip().lstrip("^~>=<v ").split(".")
    try:
        return int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
    except (ValueError, IndexError):
        return (0, 0)


def version_gte(a: str, b: str) -> bool:
    return php_major_minor(a) >= php_major_minor(b)


def version_lt(a: str, b: str) -> bool:
    return php_major_minor(a) < php_major_minor(b)


def normalize_php_version(raw: str) -> str | None:
    """Extract a major.minor PHP version from a constraint/string, or None."""
    import re
    if not raw:
        return None
    # Find first X.Y
    m = re.search(r"(\d+)\.(\d+)", raw)
    if not m:
        return None
    return f"{m.group(1)}.{m.group(2)}"
