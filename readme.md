# 🚀 Smart Docker Wizard for Laravel

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Laravel Support](https://img.shields.io/badge/Laravel-8%20--%2011-red.svg)](https://laravel.com)
[![Python Version](https://img.shields.io/badge/Python-3.8+-blue.svg)](https://www.python.org)

**Smart Docker Wizard** is a powerful automation tool designed to take the pain out of Dockerizing Laravel applications. It intelligently analyzes your project, detects requirements, and generates **highly optimized, production-ready** Docker configurations.

---

## 🏗️ Architecture

```mermaid
graph TD
    A[Laravel Project] --> B{Project Analyzer}
    B --> C[PHP Version Detection]
    B --> D[Database Detection]
    B --> E[Package & Extensions]
    B --> F[Node/Vite Detection]
    
    G[Configuration Wizard] --> H[Interactive Mode]
    G --> I[Env Mode wizard.env]
    
    C & D & E & F & H & I --> J[Docker Generator]
    
    J --> K[Dockerfile]
    J --> L[docker-compose.yml]
    J --> M[nginx.conf]
    J --> N[Makefile]
    J --> O[.github-ci.yml]
```

---

## ✨ Key Features

### 🧠 Intelligent Scanning
- **PHP Version Detection**: Automatically suggests the best PHP-FPM image (8.0 to 8.4).
- **Extension Awareness**: Detects and installs required PHP extensions (GD, Redis, PDO, etc.) based on your `composer.json`.
- **Database Smart-Config**: Configures MySQL, PostgreSQL, or SQLite with appropriate drivers and health checks.
- **Frontend Awareness**: Detects **Vite** or **Laravel Mix** and prepares the environment accordingly.

### ⚡ Performance Optimized
- **PHP-FPM Tuning**: Optimized `pm.max_children` and server settings for high traffic.
- **Opcache Enabled**: Pre-configured Opcache settings for maximum PHP execution speed.
- **Nginx Gzip & Security**: Compressed delivery and essential security headers included.
- **Image Intelligence**: Displays local image cache status to avoid redundant downloads.

### 🛠️ Developer Friendly
- **Interactive Mode**: A clean, guided CLI experience with resource size estimates.
- **Non-Interactive Mode**: Use a `wizard.env` for rapid, automated setups.
- **Makefile Integration**: Easy-to-remember commands like `make up`, `make artisan`, and `make shell`.
- **CI/CD Ready**: Generates GitHub Actions workflows out of the box.

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python 3.8+**
- **Docker & Docker Compose**
- A Laravel Project (Root directory)

### 2. Installation
Clone this repository and install dependencies:

```bash
git clone https://github.com/binary-nomad-x/smart-docker-wizard.git
cd smart-docker-wizard
pip install -r requirements.txt
```

### 3. Usage

#### Option A: Interactive Wizard (Recommended)
Simply run the tool and follow the prompts:

```bash
python main.py
```

#### Option B: Automated setup with Env
1. Copy the sample environment file:
   ```bash
   cp wizard.sample.env wizard.env
   ```
2. Modify `wizard.env` with your project settings.
3. Run the tool:
   ```bash
   python main.py --no-interactive
   ```


---

## 📦 Generated Files

| File | Purpose |
| :--- | :--- |
| `Dockerfile` | Multi-stage, optimized PHP-FPM image. |
| `docker-compose.yml` | Orchestrates PHP, Nginx, DB, Redis, and Mailpit. |
| `nginx.conf` | High-performance server configuration. |
| `Makefile` | Standard commands for daily development. |
| `.dockerignore` | Optimized to keep images lightweight. |

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request. For major changes, please open an issue first to discuss what you would like to change.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request


---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

---

<p align="center">Made with ❤️ for the Laravel Community</p>
