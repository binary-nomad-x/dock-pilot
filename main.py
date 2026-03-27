"""
Smart Docker Wizard - Main Entry Point.
Complete Laravel Dockerization Tool with Interactive Configuration.
"""

import os
import sys
import subprocess
from typing import Optional

import click
import questionary
from core.analyzer import ProjectAnalyzer
from core.interactive import InteractiveWizard
from core.env_wizard import EnvWizard
from core.generator import DockerGenerator
from core.utils import (
    print_success, print_warning, print_error, 
    print_info, print_header, Colors, is_docker_running, check_docker_image
)


def run_docker_command(command: str, working_dir: str) -> bool:
    """
    Run Docker command and return success status.
    
    Args:
        command: Docker command to execute
        working_dir: Directory to run command in
    
    Returns:
        True if command succeeded, False otherwise
    """
    try:
        print_info(f"Running: {command}")
        result = subprocess.run(
            command,
            shell=True,
            cwd=working_dir,
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print_success("Command completed successfully!")
            return True
        else:
            print_error(f"Command failed: {result.stderr}")
            return False
    
    except Exception as e:
        print_error(f"Error running command: {str(e)}")
        return False



def post_generation_setup(project_path: str, config: dict) -> None:
    """
    Perform post-generation setup tasks with intelligent image awareness.
    """
    print_header("\n🔧 SMART POST-GENERATION SETUP\n")
    
    # Analyze image status
    php_image = f"php:{config['php_version']}-fpm-{config['base_image']}"
    nginx_image = f"nginx:{'alpine' if config['base_image'] == 'alpine' else 'stable'}"
    
    images_to_check = [php_image, nginx_image]
    if config['services'].get('redis'):
        images_to_check.append(f"redis:{'alpine' if config['base_image'] == 'alpine' else 'bullseye'}")
    
    missing_images = [img for img in images_to_check if not check_docker_image(img)]
    
    if missing_images:
        print_info(f"The following base images are missing locally: {', '.join(missing_images)}")
        pull_choice = questionary.confirm("Do you want to pull missing images first? (Recommended)", default=True).ask()
        if pull_choice:
            for img in missing_images:
                print_info(f"Pulling {img}...")
                subprocess.run(f"docker pull {img}", shell=True)
    else:
        print_success("All required base images are already available locally!")

    # Ask if user wants to build Docker images
    build_choice = questionary.confirm(
        "Do you want to build your application containers now?",
        default=True
    ).ask()
    
    if build_choice:
        print_info("Building Docker images...")
        success = run_docker_command(
            "docker-compose build",
            project_path
        )
        
        if success:
            # Ask if user wants to start containers
            start_choice = questionary.confirm(
                "Do you want to start Docker containers now?",
                default=True
            ).ask()
            
            if start_choice:
                print_info("Starting Docker containers...")
                run_docker_command(
                    "docker-compose up -d",
                    project_path
                )
                
                # Ask about Laravel setup
                setup_choice = questionary.confirm(
                    "Do you want to run Laravel setup commands?",
                    default=True
                ).ask()
                
                if setup_choice:
                    print_info("Running Laravel setup...")
                    
                    # Install dependencies
                    run_docker_command(
                        "docker-compose exec app composer install --no-interaction",
                        project_path
                    )
                    
                    # Copy .env if needed
                    run_docker_command(
                        "docker-compose exec app cp .env.example .env",
                        project_path
                    )
                    
                    # Generate app key
                    run_docker_command(
                        "docker-compose exec app php artisan key:generate",
                        project_path
                    )
                    
                    # Run migrations
                    migrate_choice = questionary.confirm(
                        "Run database migrations?",
                        default=True
                    ).ask()
                    
                    if migrate_choice:
                        run_docker_command(
                            "docker-compose exec app php artisan migrate",
                            project_path
                        )
    
    # Show completion message
    print_header("\n✨ DOCKERIZATION COMPLETE!\n")
    
    print(f"""
{Colors.GREEN}Your Laravel project is now Dockerized!{Colors.ENDC}

{Colors.BOLD}Quick Commands:{Colors.ENDC}
  • Start:    docker-compose up -d
  • Stop:     docker-compose down
  • Logs:     docker-compose logs -f
  • Shell:    docker-compose exec app bash
  • Restart:  docker-compose restart

{Colors.BOLD}Access URLs:{Colors.ENDC}
  • Application: http://localhost:8000
  • Mailpit:     http://localhost:8025
  {'• Redis Insight: http://localhost:8001' if config.get('services', {}).get('redis') else ''}

{Colors.BOLD}Next Steps:{Colors.ENDC}
  1. Update .env DB_HOST to 'db'
  2. Update .env REDIS_HOST to 'redis' (if using Redis)
  3. Add container IPs to /etc/hosts if needed
  4. Configure your IDE for Docker development

{Colors.WARNING}Note: Make sure Docker Desktop is running before starting containers.{Colors.ENDC}
""")


@click.command()
@click.option('--path', '-p', default=os.getcwd(), help='Laravel project path')
@click.option('--env-file', '-e', default='wizard.env', help='Configuration environment file')
@click.option('--interactive/--no-interactive', default=True, help='Run in interactive mode')
def main(path: str, env_file: str, interactive: bool) -> None:
    """Main entry point for Smart Docker Wizard."""
    print_header("🚀 SMART DOCKER WIZARD FOR LARAVEL\n")
    print_info("Complete Laravel Dockerization Tool\n")
    
    # Check if Docker is running
    if not is_docker_running():
        print_error("Docker is not running! Please start Docker Desktop/Daemon first.")
        if interactive:
            cont = questionary.confirm("Continue anyway? (Most features will fail)", default=False).ask()
            if not cont:
                sys.exit(1)
        else:
            sys.exit(1)

    # Get project path
    project_path = os.path.abspath(path)
    
    # Validate project path
    if not os.path.exists(project_path):
        print_error(f"Path does not exist: {project_path}")
        sys.exit(1)
    
    # Initialize and run analyzer
    analyzer = ProjectAnalyzer(project_path)
    config = analyzer.scan()
    
    # Check if it's a Laravel project
    if not config['is_laravel']:
        print_warning("This doesn't appear to be a Laravel project.")
        if interactive:
            continue_choice = questionary.confirm(
                "Continue anyway? (Some features may not work)",
                default=False
            ).ask()
            
            if not continue_choice:
                print_info("Exiting...")
                sys.exit(0)
        else:
            print_error("Non-Laravel project detected and interactive mode disabled. Exiting.")
            sys.exit(0)
    
    # Decide between interactive and env-based configuration
    env_config_path = os.path.join(project_path, env_file)
    if os.path.exists(env_config_path):
        print_info(f"Found configuration file: {env_file}")
        wizard = EnvWizard(config, env_config_path)
        config = wizard.run()
    elif interactive:
        # Run interactive wizard if no env file found and interactive is True
        wizard = InteractiveWizard(config)
        config = wizard.run()
    else:
        print_error(f"No configuration file found at {env_config_path} and interactive mode is disabled.")
        sys.exit(1)
    
    # Final Confirmation for non-interactive
    if not interactive:
        print_info("Proceeding with environment-loaded configuration.")

    # Generate Docker files
    generator = DockerGenerator(config, project_path)
    generator.generate_all()
    
    # Post-generation setup
    if interactive:
        post_generation_setup(project_path, config)
    else:
        print_info("Skipping post-generation interactive setup. Build your containers with 'docker-compose build'.")
    

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n" + Colors.WARNING + "⚠ Operation cancelled by user." + Colors.ENDC)
        sys.exit(0)
    except Exception as e:
        print_error(f"Unexpected error: {str(e)}")
        sys.exit(1)