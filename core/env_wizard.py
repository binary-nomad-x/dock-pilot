"""
Environment Configuration Module.
Loads project configuration from wizard.env or .env file.
"""

import os
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from .utils import print_info, print_success, print_warning

class EnvWizard:
    """
    Configuration wizard for loading preferences from environment variables.
    Supports non-interactive mode.
    """
    
    def __init__(self, config: Dict[str, Any], env_path: str):
        """Initialize with current config and path to env file."""
        self.config = config
        self.env_path = env_path
    
    def run(self) -> Dict[str, Any]:
        """
        Loads configuration from environment variables.
        Merges them into the existing config.
        """
        print_info(f"Loading configuration from {os.path.basename(self.env_path)}...")
        
        # Load the environmental file
        if os.path.exists(self.env_path):
            load_dotenv(self.env_path, override=True)
        else:
            print_warning(f"Configuration file {self.env_path} not found.")
            return self.config

        # Map environment variables to config keys
        mapping = {
            'DOCKER_BASE_IMAGE': 'base_image',
            'DOCKER_PHP_VERSION': 'php_version',
            'DOCKER_DB_DRIVER': 'db_driver',
            'DOCKER_DB_NAME': 'db_name',
            'DOCKER_DB_USER': 'db_user',
            'DOCKER_DB_PASSWORD': 'db_password',
            'DOCKER_DB_PORT': 'db_port',
            'DOCKER_PLATFORM': 'platform',
            'DOCKER_GENERATE_MAKEFILE': 'generate_makefile',
            'DOCKER_GENERATE_CICD': 'generate_cicd',
            'DOCKER_HEALTH_CHECKS': 'health_checks',
            'DOCKER_PERSISTENT_VOLUMES': 'persistent_volumes',
            'DOCKER_BUILD_CACHE': 'build_cache',
            'DOCKER_PRODUCTION_MODE': 'production_mode',
        }

        user_choices = {}
        for env_key, config_key in mapping.items():
            value = os.getenv(env_key)
            if value is not None:
                # Convert string booleans to actual booleans
                if value.lower() in ('true', 'yes', '1'):
                    user_choices[config_key] = True
                elif value.lower() in ('false', 'no', '0'):
                    user_choices[config_key] = False
                else:
                    user_choices[config_key] = value

        # Specially handle services as comma separated list
        services_env = os.getenv('DOCKER_SERVICES')
        if services_env:
            service_list = [s.strip() for s in services_env.split(',')]
            user_choices['services'] = {
                'db': 'db' in service_list or 'mysql' in service_list or 'postgresql' in service_list,
                'redis': 'redis' in service_list,
                'mailpit': 'mailpit' in service_list,
                'meilisearch': 'meilisearch' in service_list,
                'nginx': True # Always included
            }
        
        if not user_choices:
            print_warning("No valid configuration found in env file.")
        else:
            print_success(f"Successfully loaded {len(user_choices)} options from env.")

        # Update and return config
        self.config.update(user_choices)
        return self.config
