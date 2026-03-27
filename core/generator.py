"""
Docker File Generator Module.
Creates Dockerfile, docker-compose.yml, and other configuration files.
"""

import os
from typing import Dict, Any
from jinja2 import Environment, FileSystemLoader
from .utils import print_success, print_info, get_line_ending


class DockerGenerator:
    """
    Generates Docker configuration files based on project analysis and user choices.
    Uses Jinja2 templates for flexible file generation.
    """
    
    def __init__(self, config: Dict[str, Any], output_path: str):
        """
        Initialize generator with configuration and output path.
        
        Args:
            config: Dictionary containing all configuration options
            output_path: Path where files will be generated
        """
        self.config = config
        self.output_path = output_path
        self.template_dir = os.path.join(os.path.dirname(__file__), '../templates')
        self.env = Environment(loader=FileSystemLoader(self.template_dir))
        self.line_ending = get_line_ending(config['os_info']['name'])
    
    def generate_all(self) -> None:
        """Generate all Docker configuration files."""
        print_info("Generating Docker configuration files...")
        
        self._generate_dockerfile()
        self._generate_compose()
        self._generate_nginx()
        
        if self.config.get('generate_makefile'):
            self._generate_makefile()
        
        if self.config.get('generate_cicd'):
            self._generate_cicd()
        
        self._generate_dockerignore()
        
        print_success("All Docker files generated successfully!")
    
    def _generate_dockerfile(self) -> None:
        """Generate Dockerfile based on PHP version and extensions."""
        template = self.env.get_template('dockerfile.j2')
        
        content = template.render(
            php_version=self.config['php_version'],
            base_image=self.config.get('base_image', 'alpine'),
            extensions=self.config['extensions'],
            db_driver=self.config['db_driver'],
            os_info=self.config['os_info'],
            production_mode=self.config.get('production_mode', False)
        )
        
        self._write_file('Dockerfile', content)
    
    def _generate_compose(self) -> None:
        """Generate docker-compose.yml with selected services."""
        template = self.env.get_template('docker-compose.j2')
        
        content = template.render(
            db_driver=self.config['db_driver'],
            db_name=self.config.get('db_name', 'laravel'),
            db_user=self.config.get('db_user', 'root'),
            db_password=self.config.get('db_password', 'root'),
            db_port=self.config.get('db_port', '3306'),
            app_env=self.config['app_env'],
            app_name=self.config.get('app_name', 'Laravel'),
            services=self.config.get('services', {}),
            health_checks=self.config.get('health_checks', True),
            persistent_volumes=self.config.get('persistent_volumes', True),
            platform=self.config.get('platform', 'linux/amd64'),
            build_cache=self.config.get('build_cache', True)
        )
        
        self._write_file('docker-compose.yml', content)
    
    def _generate_nginx(self) -> None:
        """Generate nginx.conf for web server configuration."""
        template = self.env.get_template('nginx.conf.j2')
        
        content = template.render(
            app_name=self.config.get('app_name', 'Laravel'),
            app_env=self.config['app_env']
        )
        
        self._write_file('nginx.conf', content)
    
    def _generate_makefile(self) -> None:
        """Generate Makefile for easy Docker commands."""
        template = self.env.get_template('Makefile.j2')
        
        content = template.render(
            project_name=self.config.get('app_name', 'laravel').lower().replace(' ', '_')
        )
        
        self._write_file('Makefile', content)
    
    def _generate_cicd(self) -> None:
        """Generate GitHub Actions CI/CD pipeline."""
        template = self.env.get_template('github-ci.yml.j2')
        
        content = template.render(
            php_version=self.config['php_version'],
            db_driver=self.config['db_driver']
        )
        
        # Create .github/workflows directory
        workflows_dir = os.path.join(self.output_path, '.github', 'workflows')
        os.makedirs(workflows_dir, exist_ok=True)
        
        self._write_file('.github/workflows/laravel.yml', content)
    
    def _generate_dockerignore(self) -> None:
        """Generate .dockerignore file."""
        content = """# Dependencies
vendor/
node_modules/

# Environment files
.env
.env.local
.env.*.local

# IDE files
.idea/
.vscode/
*.swp
*.swo

# OS files
.DS_Store
Thumbs.db

# Logs
logs/
*.log

# Cache
bootstrap/cache/*
storage/framework/cache/*
storage/framework/sessions/*
storage/framework/views/*

# Tests
tests/
phpunit.xml

# Documentation
README.md
docs/

# Docker files (prevent recursion)
Dockerfile
docker-compose*.yml
.dockerignore
"""
        
        self._write_file('.dockerignore', content)
    
    def _write_file(self, filename: str, content: str) -> None:
        """
        Write content to file with appropriate line endings.
        
        Args:
            filename: Name of the file to create
            content: Content to write to the file
        """
        # Handle Windows line endings
        if self.config['os_info']['is_windows']:
            content = content.replace('\n', self.line_ending)
        
        # Create directory if it doesn't exist
        filepath = os.path.join(self.output_path, filename)
        directory = os.path.dirname(filepath)
        if directory and not os.path.exists(directory):
            os.makedirs(directory, exist_ok=True)
        
        # Write file
        with open(filepath, 'w', newline='') as f:
            f.write(content)
        
        print_success(f"Created: {filename}")