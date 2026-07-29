# AGENTS.md

## Cursor Cloud specific instructions

This repo is a single Python 3 CLI tool (**GCN to Excel**): it reads a scanned
Vietnamese land-use certificate PDF, sends page images to the Anthropic Claude
API for structured extraction, and writes the 16 extracted fields into a copy of
an Excel template (see `README.md`). There is no web server, database, or other
long-running service.

### Environment
- Dependencies are installed into a virtualenv at `.venv/` by the startup update
  script (`requirements.txt` + `pytest`). Always invoke tools via `.venv/bin/...`
  (e.g. `.venv/bin/python`, `.venv/bin/pytest`); the venv is not auto-activated.
- `python3-venv` is a system package installed in the VM snapshot (not in the
  update script). If `python3 -m venv` ever fails with an `ensurepip` error,
  reinstall it with `sudo apt-get install -y python3.12-venv`.

### Test / lint / build / run
- Tests: `.venv/bin/python -m pytest tests/` (10 smoke tests for PDF rendering
  and the OOXML Excel writer; no API key or network needed).
- Lint: there is no configured linter. Use `.venv/bin/python -m py_compile *.py`
  for a basic syntax/build check.
- Run (full pipeline): `.venv/bin/python gcn_to_excel.py <file.pdf> --template <template.xlsx>`
  — requires a valid `ANTHROPIC_API_KEY` (put it in `.env`, copied from
  `.env.example`) plus outbound HTTPS to Anthropic.
- Run (no API key needed): `.venv/bin/python scripts/roundtrip_check.py --template tests/fixtures/synthetic_template.xlsx --out /tmp/check.xlsx`
  exercises the core template-safe Excel writer and verifies file integrity.

### Gotchas
- `config.py` pins `MODEL_NAME = "claude-sonnet-5"`; if a live run returns a
  model-not-found error, the model name (not the setup) is the cause.
- `.gitignore` blocks committing `*.pdf` and `*.xlsx` (except the test fixture
  under `tests/fixtures/`) and `.env` — these contain personal data, do not
  force-add them.
