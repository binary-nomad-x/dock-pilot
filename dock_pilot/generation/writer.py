"""Safe file writer: backups, dry-run, diff preview, LF line endings."""
from __future__ import annotations

import difflib
import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime


@dataclass
class WriteResult:
    path: str
    action: str  # created|updated|unchanged|skipped|would-create|would-update
    backup_path: str | None = None
    diff: str | None = None


class FileWriter:
    def __init__(self, root: str, dry_run: bool = False, backup: bool = True):
        self.root = root
        self.dry_run = dry_run
        self.backup = backup
        self.results: list[WriteResult] = []

    # Never touch Laravel application source code or real env files (hard guardrail).
    _DENIED_PREFIXES = (
        "app/", "bootstrap/", "config/", "database/", "resources/", "routes/", "tests/", "public/", "vendor/",
    )
    _DENIED_EXACT = {
        "composer.json", "composer.lock", "artisan", "package.json", "phpunit.xml", ".env",
    }
    _ALLOWED_ENV_EXAMPLE = ".env.docker.example"

    def _abs(self, rel: str) -> str:
        return os.path.join(self.root, rel)

    def _assert_safe_path(self, rel_path: str) -> None:
        rel = rel_path.replace("\\", "/")
        if not rel or os.path.isabs(rel_path) or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
            raise ValueError(f"Refusing absolute or empty output path: {rel_path}")
        while rel.startswith("./"):
            rel = rel[2:]
        if rel in {"..", ""} or rel.startswith("../") or "/../" in rel or rel.endswith("/.."):
            raise ValueError(f"Refusing path traversal output path: {rel_path}")
        if rel in self._DENIED_EXACT or rel.startswith(self._DENIED_PREFIXES):
            raise ValueError(f"Refusing to write application source file: {rel_path}")
        # .env and real .env.* files are forbidden; only the generated example is allowed.
        if rel.startswith(".env") and rel != self._ALLOWED_ENV_EXAMPLE:
            raise ValueError(f"Refusing to write environment secret file: {rel_path}")

    def write(self, rel_path: str, content: str, *, executable: bool = False) -> WriteResult:
        self._assert_safe_path(rel_path)
        # Enforce LF
        content = content.replace("\r\n", "\n").replace("\r", "\n")
        path = self._abs(rel_path)
        os.makedirs(os.path.dirname(path), exist_ok=True) if os.path.dirname(path) else None

        existing = None
        if os.path.exists(path):
            try:
                with open(path, encoding="utf-8", errors="ignore", newline="") as f:
                    existing = f.read()
            except Exception:
                existing = None

        if existing == content:
            res = WriteResult(path=rel_path, action="unchanged")
            self.results.append(res)
            return res

        diff = None
        if existing is not None:
            diff = "".join(difflib.unified_diff(
                existing.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile=f"a/{rel_path}",
                tofile=f"b/{rel_path}",
            ))

        if self.dry_run:
            action = "would-update" if existing is not None else "would-create"
            res = WriteResult(path=rel_path, action=action, diff=diff)
            self.results.append(res)
            return res

        backup_path = None
        if existing is not None and self.backup:
            ts = datetime.now().strftime("%Y%m%d%H%M%S")
            backup_path = f"{path}.bak.{ts}"
            shutil.copy2(path, backup_path)
            backup_path = os.path.relpath(backup_path, self.root)

        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(content)

        if executable:
            try:
                os.chmod(path, 0o755)
            except Exception:
                pass

        action = "updated" if existing is not None else "created"
        res = WriteResult(path=rel_path, action=action, backup_path=backup_path, diff=diff)
        self.results.append(res)
        return res

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for r in self.results:
            counts[r.action] = counts.get(r.action, 0) + 1
        return counts
