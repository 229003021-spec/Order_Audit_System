# FactoryFlow — Public Repository & Submission Readiness Checklist

- [x] **No secrets committed**: `.gitignore` excludes `.env`, `.venv/`, `*.db*`, `node_modules/`, `dist/`, `*.tsbuildinfo`; `.env.example` holds only safe placeholders.
- [x] **Deterministic seed & safeguards**: `backend/app/seeds/benchmark_seed.py` seeds all 6 demo accounts (`Demo@123`) safely and requires `--reset --confirm-destroy-demo-data` (and blocks `APP_ENV=production`) for destructive resets.
- [x] **Migrations verified**: `alembic upgrade head` and `alembic downgrade base` (`0001`–`0003`, including `gst_rates` master) tested via `pytest`.
- [x] **Backend, Frontend & Benchmark tests passing**: `pytest -v` (**17 passed**) verifies RBAC, User Management CRUD, `gst_rates` CRUD, FEFO batches, due-date ageing, GST splits, weighted-average costing, dashboard totals, and full benchmark; `tsc -b && vite build` compiles cleanly.
- [x] **Deployment & Documentation ready**: `README.md`, `DESIGN_NOTE.md`, `docs/design-note.md`, `docs/design-note.pdf`, `docs/DEMO_SCRIPT.md`, `docker-compose.yml`, `render.yaml`, `frontend/vercel.json`, and `.github/workflows/`.
- [x] **GitHub repository**: Clean commits pushed to `229003021-spec/Order_Audit_System`.
