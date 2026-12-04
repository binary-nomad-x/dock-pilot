from .project import detect_project
from .php import resolve_php_version
from .extensions import detect_extensions
from .services import detect_services
from .frontend import detect_frontend

__all__ = [
    "detect_project",
    "resolve_php_version",
    "detect_extensions",
    "detect_services",
    "detect_frontend",
]
