# Decisions

Conservative / explicit choices made during the Dock Pilot refactor.

- **Python floor bumped to 3.10 (from 3.8).** Rationale: 3.8 is EOL; the new architecture uses dataclasses, `X | Y` unions, `match`-free but typed code, and `tomllib` is not required (we avoid it for 3.10). `python main.py` shim remains. Documented here per mission instructions.
- **Legacy config compatibility:** `dockpilot.env` is canonical; if missing, loader will also read `wizard.env` and emit a deprecation warning. `wizard.sample.env` kept as a copy/redirect note? (will be renamed to `dockpilot.sample.env` and legacy name documented).
- **Default runtime:** `fpm` (nginx+php-fpm). Octane only recommended when `laravel/octane` is already present; never forced.
- **Alpine:** supported only when explicitly selected (`--base alpine` / config). Default base is `bookworm` (Debian slim) to avoid musl/glibc surprises.
- **EOL PHP:** refused for `--profile=production` unless `--force-eol`; warning printed otherwise.
- **Secret handling:** only `.env.example` (preferred) / `.env` KEYS are read for inference; values are never copied into generated artifacts or logs.
- **Windows dev host:** generated files use LF (`\n`) line endings; `.gitattributes` emitted for `*.sh text eol=lf`.
- **Compose command:** generated docs/Makefile prefer `docker compose` (v2); Makefile also documents v1 fallback note where relevant.
