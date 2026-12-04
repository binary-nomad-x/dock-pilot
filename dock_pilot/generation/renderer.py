"""Jinja2 rendering with StrictUndefined (generation layer)."""
from __future__ import annotations

import os
from typing import Any, Dict

from jinja2 import Environment, FileSystemLoader, StrictUndefined


class TemplateRenderer:
    def __init__(self, template_dir: str | None = None):
        self.template_dir = template_dir or os.path.join(os.path.dirname(__file__), "..", "templates")
        self.env = Environment(
            loader=FileSystemLoader(self.template_dir),
            undefined=StrictUndefined,
            autoescape=False,
            keep_trailing_newline=True,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def render(self, template_name: str, context: Dict[str, Any]) -> str:
        tpl = self.env.get_template(template_name)
        # Normalize to LF
        out = tpl.render(**context)
        out = out.replace("\r\n", "\n").replace("\r", "\n")
        if not out.endswith("\n"):
            out += "\n"
        return out
