"""
Utility functions for colors, logging, and OS detection.
All terminal output formatting happens here.
"""

import sys
import platform
import subprocess
from typing import Optional, List, Dict, Any

class Colors:
    """ANSI color codes for terminal output."""
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'


def print_success(message: str) -> None:
    """Print success message with green checkmark."""
    print(f"{Colors.GREEN}{Colors.BOLD}✓ {message}{Colors.ENDC}")


def print_warning(message: str) -> None:
    """Print warning message with yellow warning sign."""
    print(f"{Colors.WARNING}⚠ {message}{Colors.ENDC}")


def print_error(message: str) -> None:
    """Print error message with red cross."""
    print(f"{Colors.FAIL}✗ {message}{Colors.ENDC}")


def print_info(message: str) -> None:
    """Print info message with blue info icon."""
    print(f"{Colors.BLUE}ℹ {message}{Colors.ENDC}")


def print_header(message: str) -> None:
    """Print header message with cyan color."""
    print(f"{Colors.CYAN}{Colors.BOLD}{Colors.UNDERLINE}{message}{Colors.ENDC}")


def get_os_type() -> dict:
    """
    Detect operating system and architecture.
    Returns dict with OS name, architecture, and platform string.
    """
    system = platform.system()
    processor = platform.processor()
    machine = platform.machine()
    
    os_info = {
        'name': system,
        'architecture': machine,
        'platform': f"{system}-{machine}",
        'is_apple_silicon': False,
        'is_windows': False,
        'is_wsl': False
    }
    
    if system == "Windows":
        os_info['is_windows'] = True
        # Check if running in WSL
        if 'microsoft' in platform.release().lower():
            os_info['is_wsl'] = True
    elif system == "Darwin":
        if "arm" in processor.lower() or machine == "arm64":
            os_info['is_apple_silicon'] = True
    
    return os_info


def get_line_ending(os_type: str) -> str:
    """Return appropriate line ending for OS."""
    if os_type == "Windows":
        return "\r\n"
    return "\n"


def format_size(size_mb: float) -> str:
    """Format size in MB to human readable string."""
    if size_mb >= 1000:
        return f"{size_mb/1000:.1f}GB"
    return f"{size_mb:.0f}MB"


def check_docker_image(image_name: str) -> bool:
    """
    Check if a Docker image exists locally.
    
    Args:
        image_name: Name of the image to check
        
    Returns:
        True if image exists, False otherwise
    """
    try:
        result = subprocess.run(
            ["docker", "images", "-q", image_name],
            capture_output=True,
            text=True,
            check=False
        )
        return len(result.stdout.strip()) > 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False


def get_docker_images() -> List[str]:
    """
    Get list of all local Docker images.
    
    Returns:
        List of image names/tags
    """
    try:
        result = subprocess.run(
            ["docker", "images", "--format", "{{.Repository}}:{{.Tag}}"],
            capture_output=True,
            text=True,
            check=False
        )
        return result.stdout.strip().split('\n')
    except (subprocess.SubprocessError, FileNotFoundError):
        return []


def is_docker_running() -> bool:
    """
    Check if Docker daemon is running.
    
    Returns:
        True if running, False otherwise
    """
    try:
        result = subprocess.run(
            ["docker", "info"],
            capture_output=True,
            text=True,
            check=False
        )
        return result.returncode == 0
    except (subprocess.SubprocessError, FileNotFoundError):
        return False