"""
Backward-compatible entry point for Dock Pilot.

Prefer: `dockpilot ...` (after `pip install -e .`) or `python -m dock_pilot`.
This shim keeps `python main.py` working.
"""
from __future__ import annotations

import sys


def _legacy_to_new_argv(argv: list[str]) -> list[str]:
    """Map legacy flags to the new CLI when possible."""
    # Legacy: python main.py --path X --env-file wizard.env --no-interactive
    # New:    dockpilot generate --path X --config wizard.env --no-interactive
    if not argv:
        return ["generate"]
    # If user already used a subcommand, pass through
    if argv[0] in {"scan", "generate", "doctor", "verify", "-h", "--help"}:
        return argv
    # Translate legacy flags
    out = ["generate"]
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in ("--env-file", "-e") and i + 1 < len(argv):
            out.extend(["--config", argv[i + 1]])
            i += 2
            continue
        if a == "--no-interactive":
            out.append("--no-interactive")
            i += 1
            continue
        if a == "--interactive":
            # interactive is default in new CLI
            i += 1
            continue
        # pass through (--path/-p and others)
        out.append(a)
        i += 1
    return out


def main() -> int:
    from dock_pilot.cli import main as cli_main

    argv = _legacy_to_new_argv(sys.argv[1:])
    return cli_main(argv)


if __name__ == "__main__":
    raise SystemExit(main())
