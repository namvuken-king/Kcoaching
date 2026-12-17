# Kcoaching

TFT Automation: a simulator-first coaching toolchain with a read-only live advisor.

**Status:** Feature freeze (D-5/D-6). **P0–P4 are approved** (P1 `0094a9b`, P2 `134b2f62`, P3 tip `300ab35` / content `2718484`, **P4 `7eb8c0e`**). **P5 has code and is under re-review.** No meta_sync / Data Dragon / P6 until approved. Default branch: **master**.

## Where things live

- `docs/` — specification v2.1 (Vietnamese). Start with `docs/README.md`, then `docs/CURSOR_IMPLEMENTATION_GUIDE.md`.
- `code/` — implementation. Python package `tft_automation` is under `code/apps/backend`. App config is under `code/config`.
- `.cursor/rules/tft-automation.mdc` — safety and layering rules for agents.
- `.github/workflows/ci.yml` — lint, types, import contracts, and unit/safety tests.

There is no dashboard in this phase.

## Backend

Requires Python 3.12.

```bash
cd code/apps/backend
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"
.venv/Scripts/tft-automation --version
.venv/Scripts/tft-automation config --env dev
```

Checks (from `code/apps/backend`; CI fails the job if any step fails, including `lint-imports`):

```bash
python -m ruff check src tests ../../tools
python -m ruff format --check src tests ../../tools
python -m mypy
lint-imports
python -m pytest -m "unit or safety"
```

`pytest-timeout` defaults to `timeout_method = signal` (Linux/CI) so a hung test fails without killing the whole process. On Windows, `signal` is unsupported — `tests/conftest.py` switches to `thread`, or pass `--timeout-method=thread` explicitly.

Optional DoD soak/benchmark (not in the unit+safety job; params in `tests/fixtures/p4_e0*.yaml`):

```bash
python -m pytest -m "benchmark and e2e" tests/e2e/test_e02_realtime.py -q --no-cov
python -m pytest -m soak tests/e2e/test_e05_soak.py -q --no-cov
```

### `lint-imports` on Windows (WDAC)

Some Windows machines block the Rust extension used by `grimp` (Application Control). Prefer running import contracts in **WSL (Ubuntu)**:

```bash
# once: in WSL
sudo apt update && sudo apt install -y python3.12 python3.12-venv
cd /mnt/d/Project/Kcoaching/code/apps/backend
python3.12 -m venv .venv-wsl
source .venv-wsl/bin/activate
python -m pip install -e ".[dev]"
lint-imports
```

Or rely on GitHub Actions (`ubuntu-latest`), where `Import contracts` is a required step.

Default policy is `study_only`. Realtime advisor flags stay off. Live Advisor never sends input to the game client.

JSON Schemas for the core models are generated into `code/packages/schemas/` by `code/tools/export_schemas.py`.
