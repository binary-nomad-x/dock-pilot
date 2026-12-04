"""
Dock Pilot knowledge matrix.

Pure data + small pure helpers. No disk I/O, no side effects.
This is the single source of truth for version/extension/service intelligence.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# Laravel major version -> minimum PHP version (floor).
LARAVEL_PHP_FLOORS: Dict[int, str] = {
    8: "8.0",
    9: "8.0",
    10: "8.1",
    11: "8.2",
    12: "8.2",
    13: "8.3",
}

# PHP versions Dock Pilot knows about, ordered newest-first for selection.
PHP_SUPPORTED: List[str] = ["8.5", "8.4", "8.3", "8.2", "8.1", "8.0"]

# EOL versions (no security support). Production should refuse these.
PHP_EOL: set[str] = {"8.0", "8.1"}

# Default when nothing else can be resolved (conservative, supported).
PHP_DEFAULT: str = "8.3"

# Upper bound we will recommend (current stable GA track).
REASONABLE_PHP_MAX: str = "8.4"

# Base image preference: bookworm slim by default.
DEFAULT_BASE_OS = "bookworm"

# DB driver (from env/config) -> (composer ext, service kind, default port, healthcheck kind)
DB_DRIVER_MAP: Dict[str, Dict[str, str]] = {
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

# Base extensions every Laravel app needs.
BASE_EXTENSIONS: List[str] = [
    "bcmath",
    "ctype",
    "curl",
    "dom",
    "fileinfo",
    "mbstring",
    "openssl",
    "pdo",
    "tokenizer",
    "xml",
    "zip",
]

# Packages that imply PHP extensions. Tuple of (package_substring_or_exact, extensions, reason).
# Matched case-insensitively against composer package names.
PACKAGE_EXTENSION_MAP: List[Tuple[str, List[str], str]] = [
    ("predis/predis", ["redis"], "predis/predis uses the Redis PHP extension for better performance (and is common alongside phpredis)."),
    ("laravel/horizon", ["redis", "pcntl", "posix"], "laravel/horizon requires Redis and pcntl/posix for process control."),
    ("laravel/octane", ["pcntl", "posix", "sockets"], "laravel/octane requires pcntl/posix/sockets for worker management."),
    ("laravel/reverb", ["pcntl", "posix", "sockets"], "laravel/reverb websocket server needs process-control and socket extensions."),
    ("spatie/image", ["exif", "gd"], "spatie/image needs gd (or imagick) and exif for image manipulation."),
    ("intervention/image", ["gd", "exif"], "intervention/image needs gd and exif for image processing."),
    ("intervention/image-laravel", ["gd", "exif"], "intervention/image-laravel needs gd and exif for image processing."),
    ("maatwebsite/excel", ["zip", "gd"], "maatwebsite/excel needs zip and gd for spreadsheet import/export."),
    ("phpoffice/phpspreadsheet", ["zip", "gd"], "phpspreadsheet needs zip and gd."),
    ("spatie/laravel-pdf", ["gd"], "spatie/laravel-pdf/browsershot stack may need gd; chromium is handled separately."),
    ("spatie/browsershot", ["exif"], "spatie/browsershot renders pages via chromium (handled separately)."),
    ("pusher/pusher-php-server", ["curl"], "pusher SDK uses curl."),
    ("pusher/pusher-http-laravel", ["curl"], "pusher SDK uses curl."),
    ("guzzlehttp/guzzle", ["curl"], "guzzle requires curl."),
    ("laravel/scout", [], "laravel/scout detected (search service inferred from driver/env)."),
    ("meilisearch/meilisearch-php", [], "meilisearch PHP client detected."),
    ("typesense/typesense-php", [], "typesense PHP client detected."),
    ("algolia/algoliasearch-client-php", [], "algolia client detected (SaaS; no local service container)."),
    ("league/flysystem-aws-s3-v3", [], "S3 flysystem driver detected (MinIO offered for local dev)."),
    ("aws/aws-sdk-php", [], "AWS SDK detected (S3/SES etc. may be used)."),
    ("laravel/socialite", ["curl"], "socialite uses HTTP clients requiring curl."),
    ("laravel/passport", ["openssl"], "passport requires openssl."),
    ("laravel/sanctum", [], "sanctum detected (no extra extension)."),
    ("doctrine/dbal", ["pdo"], "doctrine/dbal uses PDO."),
    ("barryvdh/laravel-dompdf", ["gd", "mbstring"], "dompdf needs gd and mbstring."),
    ("simplesoftwareio/simple-qrcode", ["gd"], "qrcode generation needs gd."),
    ("fakerphp/faker", ["intl"], "faker benefits from intl for localized data."),
    ("nesbot/carbon", ["intl"], "carbon localization benefits from intl."),
    ("laravel/tinker", [], "tinker detected (dev tool)."),
    ("ext-intl", ["intl"], "intl extension explicitly required."),
    ("ext-gmp", ["gmp"], "gmp extension explicitly required."),
    ("ext-bcmath", ["bcmath"], "bcmath extension explicitly required."),
    ("ext-pcntl", ["pcntl"], "pcntl extension explicitly required."),
    ("ext-sockets", ["sockets"], "sockets extension explicitly required."),
    ("ext-imagick", ["imagick"], "imagick extension explicitly required."),
    ("ext-gd", ["gd"], "gd extension explicitly required."),
    ("ext-redis", ["redis"], "redis extension explicitly required."),
    ("ext-pdo_pgsql", ["pdo_pgsql"], "pdo_pgsql extension explicitly required."),
    ("ext-pdo_mysql", ["pdo_mysql"], "pdo_mysql extension explicitly required."),
    ("ext-sqlsrv", ["pdo_sqlsrv", "sqlsrv"], "sqlsrv extensions explicitly required."),
    ("ext-mongodb", ["mongodb"], "mongodb extension explicitly required."),
    ("ext-exif", ["exif"], "exif extension explicitly required."),
    ("ext-soap", ["soap"], "soap extension explicitly required."),
    ("ext-xsl", ["xsl"], "xsl extension explicitly required."),
    ("ext-ldap", ["ldap"], "ldap extension explicitly required."),
]

# Packages that imply a service/container. (package, service_key, reason)
PACKAGE_SERVICE_HINTS: List[Tuple[str, str, str]] = [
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
EXTENSION_PACKAGES: Dict[str, Dict[str, List[str]]] = {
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


def php_major_minor(version: str) -> Tuple[int, int]:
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
