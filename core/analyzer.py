"""
Project Analyzer Module.
Scans Laravel project to detect PHP version, database, extensions, and requirements.
"""

import os
import json
import re
from typing import Dict, Any, List, Optional
from .utils import print_warning, print_info, print_success, get_os_type


class ProjectAnalyzer:
    """
    Analyzes Laravel project structure and configuration.
    Extracts information from composer.json, .env, and other config files.
    """
    
    def __init__(self, project_path: str):
        """Initialize analyzer with project path."""
        self.path = project_path
        self.composer_path = os.path.join(project_path, 'composer.json')
        self.env_path = os.path.join(project_path, '.env')
        self.artisan_path = os.path.join(project_path, 'artisan')
        
        # Default configuration
        self.data: Dict[str, Any] = {
            'php_version': '8.2',
            'db_driver': 'mysql',
            'db_port': '3306',
            'db_name': 'laravel',
            'db_user': 'root',
            'db_password': 'root',
            'app_env': 'local',
            'app_name': 'Laravel',
            'app_url': 'http://localhost',
            'os_info': get_os_type(),
            'has_redis': False,
            'has_queue': False,
            'has_mailpit': True,
            'has_meilisearch': False,
            'extensions': [],
            'composer_packages': [],
            'is_laravel': False,
            'laravel_version': '10.x',
            'has_node': False,
            'node_version': '20'
        }
    
    def scan(self) -> Dict[str, Any]:
        """
        Perform complete project scan.
        Returns dictionary with all detected configuration.
        """
        print_info("Scanning project structure...")
        
        self._check_laravel()
        self._scan_composer()
        self._scan_env()
        self._detect_extensions()
        self._check_node()
        
        print_success("Project scan complete!")
        return self.data
    
    def _check_laravel(self) -> None:
        """Check if this is a Laravel project."""
        if os.path.exists(self.artisan_path):
            self.data['is_laravel'] = True
            print_info("Laravel project detected!")
            
            # Try to detect Laravel version from composer.json
            if os.path.exists(self.composer_path):
                try:
                    with open(self.composer_path, 'r') as f:
                        composer = json.load(f)
                        req = composer.get('require', {})
                        if 'laravel/framework' in req:
                            version = req['laravel/framework']
                            if '11.' in version:
                                self.data['laravel_version'] = '11.x'
                            elif '10.' in version:
                                self.data['laravel_version'] = '10.x'
                            elif '9.' in version:
                                self.data['laravel_version'] = '9.x'
                except:
                    pass
        else:
            print_warning("artisan file not found. This may not be a Laravel project.")
    
    def _scan_composer(self) -> None:
        """Scan composer.json for PHP version and packages."""
        if not os.path.exists(self.composer_path):
            print_warning("composer.json not found. Using default PHP 8.2")
            return
        
        try:
            with open(self.composer_path, 'r') as f:
                composer = json.load(f)
            
            # Detect PHP Version
            require = composer.get('require', {})
            php_version = require.get('php', '')
            
            if '8.4' in php_version:
                self.data['php_version'] = '8.4'
            elif '8.3' in php_version:
                self.data['php_version'] = '8.3'
            elif '8.1' in php_version:
                self.data['php_version'] = '8.1'
            elif '8.0' in php_version:
                self.data['php_version'] = '8.0'
            else:
                self.data['php_version'] = '8.2'
            
            # Detect app name from composer name
            composer_name = composer.get('name', '')
            if composer_name:
                self.data['app_name'] = composer_name.split('/')[-1].capitalize()
            
            # Store composer packages for extension detection
            self.data['composer_packages'] = list(require.keys())
            
            # Detect specific packages
            if 'intervention/image' in require:
                print_info("Detected: Intervention Image (GD library required)")
            
            if 'predis/predis' in require or 'phpredis' in str(require):
                self.data['has_redis'] = True
                print_info("Detected: Redis package")
            
        except Exception as e:
            print_warning(f"Could not parse composer.json: {str(e)}")
    
    def _scan_env(self) -> None:
        """Scan .env file for database and application configuration."""
        if not os.path.exists(self.env_path):
            print_warning(".env not found. Using default configuration.")
            return
        
        try:
            with open(self.env_path, 'r') as f:
                content = f.read()
            
            # Database Configuration
            db_patterns = {
                'DB_CONNECTION': 'db_driver',
                'DB_HOST': 'db_host',
                'DB_PORT': 'db_port',
                'DB_DATABASE': 'db_name',
                'DB_USERNAME': 'db_user',
                'DB_PASSWORD': 'db_password'
            }
            
            for pattern, key in db_patterns.items():
                match = re.search(rf'{pattern}=(\S+)', content)
                if match:
                    value = match.group(1).strip('"\'')
                    if key == 'db_driver':
                        # Normalize database driver names
                        if value == 'pgsql':
                            self.data['db_driver'] = 'postgresql'
                        elif value == 'sqlite':
                            self.data['db_driver'] = 'sqlite'
                        else:
                            self.data['db_driver'] = value
                    else:
                        self.data[key] = value
            
            # Application Configuration
            app_patterns = {
                'APP_ENV': 'app_env',
                'APP_NAME': 'app_name',
                'APP_URL': 'app_url'
            }
            
            for pattern, key in app_patterns.items():
                match = re.search(rf'{pattern}=(\S+)', content)
                if match:
                    self.data[key] = match.group(1).strip('"\'')
            
            # Redis Detection
            if 'REDIS_HOST' in content and 'REDIS_PORT' in content:
                self.data['has_redis'] = True
            
            # Queue Detection
            if 'QUEUE_CONNECTION' in content:
                queue_match = re.search(r'QUEUE_CONNECTION=(\S+)', content)
                if queue_match:
                    queue_driver = queue_match.group(1).strip('"\'')
                    if queue_driver in ['redis', 'database', 'sqs']:
                        self.data['has_queue'] = True
            
            # Meilisearch Detection
            if 'MEILISEARCH_HOST' in content:
                self.data['has_meilisearch'] = True
            
        except Exception as e:
            print_warning(f"Could not parse .env: {str(e)}")
    
    def _detect_extensions(self) -> None:
        """Detect required PHP extensions based on packages and configuration."""
        extensions = ['pdo', 'mbstring', 'xml', 'ctype', 'tokenizer', 'json']
        
        # Database-specific extensions
        if self.data['db_driver'] == 'mysql':
            extensions.extend(['pdo_mysql', 'mysqli'])
        elif self.data['db_driver'] == 'postgresql':
            extensions.extend(['pdo_pgsql', 'pgsql'])
        elif self.data['db_driver'] == 'sqlite':
            extensions.extend(['pdo_sqlite'])
        
        # Package-specific extensions
        packages = self.data['composer_packages']
        
        if any('image' in pkg for pkg in packages):
            extensions.append('gd')
            print_info("Adding GD extension for image processing")
        
        if any('zip' in pkg for pkg in packages):
            extensions.append('zip')
        
        if self.data['has_redis']:
            extensions.append('redis')
            print_info("Adding Redis extension")
        
        # Common Laravel extensions
        extensions.extend(['bcmath', 'curl', 'fileinfo', 'openssl'])
        
        # Remove duplicates
        self.data['extensions'] = list(set(extensions))
        print_info(f"Detected {len(self.data['extensions'])} PHP extensions")

    def _check_node(self) -> None:
        """Check for Node.js requirements."""
        package_json = os.path.join(self.path, 'package.json')
        if os.path.exists(package_json):
            self.data['has_node'] = True
            print_info("Node.js project detected (package.json found)")
            
            # Simple check for Vite vs Webpack (Mix)
            try:
                import json
                with open(package_json, 'r') as f:
                    pkg = json.load(f)
                    deps = {**pkg.get('dependencies', {}), **pkg.get('devDependencies', {})}
                    if 'vite' in deps:
                        print_info("Vite detected in package.json")
                    elif 'laravel-mix' in deps:
                        print_info("Laravel Mix detected in package.json")
            except Exception:
                pass