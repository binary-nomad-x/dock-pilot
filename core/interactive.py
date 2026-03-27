"""
Interactive CLI Module.
Handles user questions and choices using questionary library.
"""

import questionary
from typing import Dict, Any, Optional
from .utils import print_info, print_header, format_size, check_docker_image


class InteractiveWizard:
    """
    Interactive wizard for collecting user preferences.
    Shows options with descriptions and size information.
    """
    
    # Base image sizes (approximate)
    IMAGE_SIZES = {
        'alpine': {
            'php': 50,
            'nginx': 25,
            'mysql': 150,
            'postgres': 100,
            'redis': 30,
            'description': 'Lightweight, fast, but some compatibility issues'
        },
        'debian': {
            'php': 400,
            'nginx': 150,
            'mysql': 450,
            'postgres': 350,
            'redis': 120,
            'description': 'Full-featured, better compatibility, larger size'
        },
        'ubuntu': {
            'php': 450,
            'nginx': 180,
            'mysql': 480,
            'postgres': 380,
            'redis': 140,
            'description': 'Most compatible, largest size, good for production'
        }
    }
    
    def __init__(self, config: Dict[str, Any]):
        """Initialize wizard with current configuration."""
        self.config = config
        self.user_choices: Dict[str, Any] = {}
    
    def run(self) -> Dict[str, Any]:
        """
        Run interactive wizard to collect all user preferences.
        Returns dictionary with user choices merged into config.
        """
        print_header("\n🎯 DOCKER CONFIGURATION WIZARD\n")
        
        self._select_base_image()
        self._select_services()
        self._select_features()
        self._select_build_options()
        self._confirm_generation()
        
        # Merge user choices with config
        self.config.update(self.user_choices)
        return self.config
    
    def _select_base_image(self) -> None:
        """Let user choose base image type with size information."""
        print_info("Select base image type:")
        
        choices = []
        
        platforms = [
            ('alpine', 'Fast & Small'),
            ('debian', 'Stable & Compatible'),
            ('ubuntu', 'Production Ready')
        ]
        
        for base, desc in platforms:
            # Check if PHP image exists locally
            image_name = f"php:{self.config['php_version']}-fpm-{base}"
            exists = check_docker_image(image_name)
            status = "(Cached locally)" if exists else "(Will be pulled/built)"
            
            size = self.IMAGE_SIZES[base]['php'] + self.IMAGE_SIZES[base]['nginx']
            choices.append(questionary.Choice(
                title=f"{base.capitalize()} (Total: ~{size}MB) - {desc} {status}",
                value=base
            ))
        
        base_image = questionary.select(
            "Which base image do you prefer?",
            choices=choices,
            default="alpine"
        ).ask()
        
        self.user_choices['base_image'] = base_image or 'alpine'
        print_info(f"Selected: {self.user_choices['base_image']}")
    
    def _select_services(self) -> None:
        """Let user choose which services to include."""
        print_info("\nSelect services to include:")
        
        services = []
        
        # Database (Required)
        db_choice = questionary.confirm(
            f"Include {self.config['db_driver'].upper()} Database?",
            default=True
        ).ask()
        services.append(('db', db_choice))
        
        # Redis
        if self.config['has_redis']:
            redis_choice = questionary.confirm(
                "Include Redis (Cache/Queue)?",
                default=True
            ).ask()
            services.append(('redis', redis_choice))
        
        # Mailpit
        mailpit_choice = questionary.confirm(
            "Include Mailpit (Email Testing)?",
            default=True
        ).ask()
        services.append(('mailpit', mailpit_choice))
        
        # Meilisearch
        if self.config['has_meilisearch']:
            meili_choice = questionary.confirm(
                "Include Meilisearch (Search Engine)?",
                default=True
            ).ask()
            services.append(('meilisearch', meili_choice))
        
        # Nginx (Required)
        services.append(('nginx', True))
        
        # Store service choices
        self.user_choices['services'] = {name: enabled for name, enabled in services}
    
    def _select_features(self) -> None:
        """Let user choose additional features."""
        print_info("\nSelect additional features:")
        
        # Makefile
        makefile = questionary.confirm(
            "Generate Makefile for easy commands?",
            default=True
        ).ask()
        self.user_choices['generate_makefile'] = makefile
        
        # CI/CD
        cicd = questionary.confirm(
            "Generate GitHub Actions CI/CD pipeline?",
            default=False
        ).ask()
        self.user_choices['generate_cicd'] = cicd
        
        # Health checks
        healthcheck = questionary.confirm(
            "Add health checks for services?",
            default=True
        ).ask()
        self.user_choices['health_checks'] = healthcheck
        
        # Volumes
        volumes = questionary.confirm(
            "Setup persistent volumes for data?",
            default=True
        ).ask()
        self.user_choices['persistent_volumes'] = volumes
    
    def _select_build_options(self) -> None:
        """Let user choose build and platform options."""
        print_info("\nSelect build options:")
        
        # Platform
        os_info = self.config['os_info']
        platform_choices = ['linux/amd64']
        
        if os_info['is_apple_silicon']:
            platform_choices.append('linux/arm64')
            print_info("Apple Silicon detected. arm64 platform available.")
        
        platform = questionary.select(
            "Select target platform:",
            choices=platform_choices,
            default='linux/amd64'
        ).ask()
        self.user_choices['platform'] = platform or 'linux/amd64'
        
        # Build cache
        cache = questionary.confirm(
            "Enable build cache for faster rebuilds?",
            default=True
        ).ask()
        self.user_choices['build_cache'] = cache
        
        # Production mode
        if self.config['app_env'] == 'production':
            prod = questionary.confirm(
                "Production environment detected. Enable production optimizations?",
                default=True
            ).ask()
            self.user_choices['production_mode'] = prod
        else:
            self.user_choices['production_mode'] = False
    
    def _confirm_generation(self) -> None:
        """Show summary and confirm before generation."""
        print_header("\n📋 CONFIGURATION SUMMARY\n")
        
        summary = [
            f"Base Image: {self.user_choices.get('base_image', 'alpine')}",
            f"PHP Version: {self.config['php_version']}",
            f"Database: {self.config['db_driver']}",
            f"Services: {', '.join([k for k, v in self.user_choices.get('services', {}).items() if v])}",
            f"Platform: {self.user_choices.get('platform', 'linux/amd64')}",
            f"Makefile: {'Yes' if self.user_choices.get('generate_makefile') else 'No'}",
            f"CI/CD: {'Yes' if self.user_choices.get('generate_cicd') else 'No'}",
            f"Health Checks: {'Yes' if self.user_choices.get('health_checks') else 'No'}"
        ]
        
        for line in summary:
            print(f"  • {line}")
        
        print()
        confirm = questionary.confirm(
            "Generate Docker files with this configuration?",
            default=True
        ).ask()
        
        if not confirm:
            print_info("Generation cancelled by user.")
            exit(0)