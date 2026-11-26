# FactoryFlow — Public Repository & Submission Readiness Checklist

- [x] **No secrets committed**: `.gitignore` excludes `.env`, `.venv/`, `*.db`, `node_modules/`, `dist/`; `.env.example` holds only safe placeholders.
- [x] **Deterministic seed & safeguards**: `backend/app/seeds/benchmark_seed.py` seeds all 6 demo accounts (`Demo@123`) safely and requires `--reset --confirm-destroy-demo-data` (and blocks `APP_ENV=production`) for destructive resets.
- [x] **Migrations verified**: `alembic upgrade head` and `alembic downgrade base` tested via `pytest`.
- [x] **Backend & Benchmark tests passing**: `pytest -v` verifies all 10+ test modules, 12 failure modes, FEFO batches, due-date ageing, GST splits, weighted-average costing, and full benchmark.
- [x] **Documentation & Design Note PDF**: `README.md`, `docs/design-note.md`, `docs/design-note.pdf` (<= 2 pages), and `docs/DEMO_SCRIPT.md`.
- [x] **GitHub repository**: Clean commits pushed to `229003021-spec` (`Order-Audit-System`).
