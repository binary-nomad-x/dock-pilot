from .extensions import detect_extensions
from .frontend import detect_frontend
from .php import resolve_php_version
from .project import detect_project
from .services import detect_services

__all__ = [
    "detect_project",
    "resolve_php_version",
    "detect_extensions",
    "detect_services",
    "detect_frontend",
]
