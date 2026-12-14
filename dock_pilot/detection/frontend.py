"""Frontend/tooling detection (read-only)."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field


@dataclass
class FrontendResult:
    has_node: bool = False
    bundler: str = "none"  # vite|mix|none
    package_manager: str = "npm"  # npm|yarn|pnpm|bun
    node_version: str = "22"
    build_command: str = ""
    install_command: str = ""
    prisma: bool = False  # prisma/schema.prisma or prisma package present
    tailwind_v4: bool = False  # @tailwindcss/vite / tailwindcss v4 present
    reasons: list[str] = field(default_factory=list)


def _read_json(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def _read_text(path: str) -> str | None:
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            return f.read().strip()
    except Exception:
        return None


def detect_frontend(project_path: str) -> FrontendResult:
    res = FrontendResult()
    pkg_path = os.path.join(project_path, "package.json")
    if os.path.exists(os.path.join(project_path, "prisma", "schema.prisma")):
        res.prisma = True
        res.has_node = True
        res.reasons.append("Prisma schema detected; Prisma client generation will run in the Node asset stage.")

    if not os.path.exists(pkg_path):
        if not res.prisma:
            res.reasons.append("No package.json found; frontend build stage will be skipped.")
        return res

    res.has_node = True
    pkg = _read_json(pkg_path) or {}
    deps = {}
    deps.update(pkg.get("dependencies", {}) or {})
    deps.update(pkg.get("devDependencies", {}) or {})

    # bundler
    if "vite" in deps or os.path.exists(os.path.join(project_path, "vite.config.js")) or os.path.exists(os.path.join(project_path, "vite.config.ts")):
        res.bundler = "vite"
        res.build_command = "npm run build"
        res.reasons.append("Vite detected (package.json/vite config); will build assets with a Node stage.")
    elif "laravel-mix" in deps or os.path.exists(os.path.join(project_path, "webpack.mix.js")):
        res.bundler = "mix"
        res.build_command = "npm run production"
        res.reasons.append("Laravel Mix detected; will build assets with a Node stage (npm run production).")
    else:
        res.bundler = "none"
        res.reasons.append("package.json found but no Vite/Mix detected; skipping asset build stage.")

    # Modern PHP/JS stack signals (detected, not guessed).
    if "prisma" in deps or "@prisma/client" in deps or res.prisma:
        res.prisma = True
        res.reasons.append("Prisma dependency detected; keeping Node tooling for `prisma generate` during build.")
    if "@tailwindcss/vite" in deps:
        res.tailwind_v4 = True
        res.reasons.append("Tailwind CSS v4 (@tailwindcss/vite) detected; Vite build stage will emit hashed CSS.")
    elif "tailwindcss" in deps:
        tw = str(deps.get("tailwindcss", ""))
        if tw.startswith(("^4", "~4", "4")) or tw == "*":
            res.tailwind_v4 = True
            res.reasons.append("Tailwind CSS v4 detected in package.json; no PostCSS config generation needed.")

    # package manager by lockfile
    if os.path.exists(os.path.join(project_path, "bun.lockb")) or os.path.exists(os.path.join(project_path, "bun.lock")):
        res.package_manager = "bun"
        res.install_command = "bun install --frozen-lockfile"
        if res.bundler == "vite":
            res.build_command = "bun run build"
        elif res.bundler == "mix":
            res.build_command = "bun run production"
        res.reasons.append("Bun lockfile detected; using bun.")
    elif os.path.exists(os.path.join(project_path, "pnpm-lock.yaml")):
        res.package_manager = "pnpm"
        res.install_command = "corepack enable && pnpm install --frozen-lockfile"
        if res.bundler == "vite":
            res.build_command = "pnpm run build"
        elif res.bundler == "mix":
            res.build_command = "pnpm run production"
        res.reasons.append("pnpm-lock.yaml detected; using pnpm via corepack.")
    elif os.path.exists(os.path.join(project_path, "yarn.lock")):
        res.package_manager = "yarn"
        res.install_command = "corepack enable && yarn install --frozen-lockfile"
        if res.bundler == "vite":
            res.build_command = "yarn build"
        elif res.bundler == "mix":
            res.build_command = "yarn production"
        res.reasons.append("yarn.lock detected; using yarn via corepack.")
    else:
        res.package_manager = "npm"
        res.install_command = "npm ci" if os.path.exists(os.path.join(project_path, "package-lock.json")) else "npm install"
        if res.bundler == "vite":
            res.build_command = "npm run build"
        elif res.bundler == "mix":
            res.build_command = "npm run production"
        res.reasons.append("Using npm (package-lock.json detected)." if os.path.exists(os.path.join(project_path, "package-lock.json")) else "Using npm (no lockfile detected; npm install fallback).")

    # node version
    node_ver = None
    # .nvmrc
    nvmrc = _read_text(os.path.join(project_path, ".nvmrc"))
    if nvmrc:
        m = re.search(r"(\d+)", nvmrc)
        if m:
            node_ver = m.group(1)
            res.reasons.append(f"Node version {node_ver} taken from .nvmrc.")
    # .node-version
    if not node_ver:
        nv = _read_text(os.path.join(project_path, ".node-version"))
        if nv:
            m = re.search(r"(\d+)", nv)
            if m:
                node_ver = m.group(1)
                res.reasons.append(f"Node version {node_ver} taken from .node-version.")
    # package.json engines.node
    if not node_ver:
        engines = pkg.get("engines", {}) or {}
        node_engine = engines.get("node")
        if isinstance(node_engine, str):
            m = re.search(r"(\d+)", node_engine)
            if m:
                node_ver = m.group(1)
                res.reasons.append(f"Node version {node_ver} taken from package.json engines.node ({node_engine}).")
    # .tool-versions
    if not node_ver:
        tv = _read_text(os.path.join(project_path, ".tool-versions"))
        if tv:
            m = re.search(r"(?m)^nodejs?\s+(\d+)", tv)
            if m:
                node_ver = m.group(1)
                res.reasons.append(f"Node version {node_ver} taken from .tool-versions.")

    if node_ver:
        res.node_version = node_ver
    else:
        res.node_version = "22"
        res.reasons.append("No Node version pin found; defaulting to Node 22 LTS.")

    return res
