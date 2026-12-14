# Infrastructure decisions — Dock Pilot

Durable memory for AI agents and maintainers. Generated Docker stacks carry their own copy of this pattern under `docs/ai-context/`; this file describes the Dock Pilot repository itself.

## Snapshot

- Product: Dock Pilot
- Repository: `binary-nomad-x/dock-pilot`
- CLI: `dockpilot` (module: `dock_pilot`; `python main.py` shim retained)
- Supported Laravel: 8–13
- Supported PHP: 8.0–8.5
- Python floor: 3.10+
- Default runtime: `fpm` (nginx + php-fpm)
- Default base image: Alpine
- AI Context Layer: generated before Docker config; also maintained at the repository root

## Decisions and reasons

| Decision | Reason |
|---|---|
| Split detection / planning / generation / verification | Makes boundaries testable and prevents accidental disk access during planning. |
| Detection never writes | Scans must be safe to run against production checkouts. |
| Planning never reads disk | The planner must be a pure function of config + detected facts, so plans are deterministic and diffable. |
| Generation consumes only a validated `BuildPlan` | Prevents hidden detection or guessing inside templates. |
| Every decision has a reason | Humans and AI agents need the decision trail to make safe follow-up edits. |
| Python 3.10+ | Python 3.8 is EOL; the typed/dataclass-heavy architecture needs modern annotations. |
| `fpm` default; Octane only when selected/present | Avoids long-lived worker state leaks by default. Generated Octane commands use `--max-requests=500`. |
| Alpine first | Smallest official PHP images; glibc is only needed for specific native dependencies. |
| Bookworm override for `sqlsrv`/`pdo_sqlsrv`, Browsershot/Chromium, Prisma | These ship glibc-linked binaries; forcing musl would produce broken images. |
| Octane stays Alpine unless a concrete edge case exists | Runtime choice alone is not evidence of a glibc requirement. |
| Zero-hallucination extensions | Only `ext-*` requirements from Laravel core, composer manifests/lockfiles, or the explicitly chosen DB driver are installed. Package names alone never imply extensions. |
| Secrets never leave the host env | Only env keys and safe non-secret selectors are read; generated env files contain placeholders. |
| LF endings + `.gitattributes` | Windows hosts otherwise emit CRLF and break shell scripts inside Linux containers. |
| Generator refuses application source writes | Infrastructure generation must never overwrite Laravel app code. |
| Healthchecks for long-running services; one-shot services gated by completion | Gives Compose a reliable readiness signal without pretending init containers are daemons. |
| Docker Hub tags verified 2026-12-14 | Prevents hallucinated tags. `minio/minio` no longer exists on Docker Hub; a verified Rancher mirror tag is used instead. |
| `dockpilot.env` canonical; `wizard.env` deprecated | Clear upgrade path for existing Smart Docker Wizard users. |
| Shared-hosting-safe profile | SQLite + local disk + sync/database queue (or explicit flag) avoids privileged sidecars. |
| AI Context Layer written first | Durable decision memory exists before any generated Docker configuration is touched. |

## Memory contract

Future changes should update both the repository copy and the generated copy of the AI context when a decision changes. Generated `AGENTS.md` names the files an agent must read before editing infrastructure.

## Validation policy

`python -m unittest`, `python -m pytest`, and `ruff check .` are the standard checks. Docker smoke tests are optional and skip when the daemon or CLI is unavailable.
