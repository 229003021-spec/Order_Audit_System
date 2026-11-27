# FactoryFlow — Integrated Order-to-Audit ERP

**Tagline:** *One Factory. One System. Complete Control.*  
**Internship Project:** Centre for Digital Infrastructure, NIT Tiruchirappalli

---

## 1. Project Overview

FactoryFlow is an end-to-end, transactionally consistent Manufacturing ERP prototype built for a small food manufacturer. It unifies field sales order entry (including mobile/PWA offline drafting), admin order approval with stock checks, GST invoicing & PDF generation, dispatch management, weighted-average purchasing, versioned Bills of Materials (BOM), atomic production costing & variance alerts, customer receivables ageing, immutable audit logging, and 16 exportable accountant reports.

## 2. Problem Statement

Small food manufacturers commonly suffer from disconnected spreadsheets for raw-material purchases, recipes, production wastage, GST billing, and customer collections—leading to negative/unreconciled stock, hidden packaging damage, inaccurate unit costing, and unverified salesman orders. FactoryFlow solves this through a single ledger-backed PostgreSQL database where every operational event produces traceable inventory, financial, and audit records.

## 3. Key Features

- **5-Role RBAC (`SALESMAN`, `ADMIN`, `PRODUCTION`, `AUDITOR`, `OWNER`)** enforced server-side with Argon2 password hashing and JWT tokens.
- **Ledger-Based Inventory Engine** (`stock_movements` + `stock_balances` + `stock_batches` with FEFO expiry tracking, `FOR UPDATE` row locking, and maker-checker stock adjustment approvals).
- **Unit Conversion Engine** supporting compatible conversions (`kg ↔ g`, `litre ↔ ml`, `carton ↔ packet`) and rejecting invalid cross-dimension conversions.
- **Versioned BOM & Atomic Production Posting** with ±3% variance alerts (consumption & yield), separate damaged-packaging tracking, direct overhead allocation, and documented reversals.
- **Mobile-First PWA Salesman Interface** with IndexedDB offline order drafts, Service Worker shell caching, automatic sync on reconnect, and server-side idempotency & price validation.
- **GST Invoicing, PDF & Dispatch** with intra-state (`CGST + SGST`) vs inter-state (`IGST`) place-of-supply rules, sequential FY numbering, partial/full dispatch, and credit notes.
- **16 Accountant Reports** with period, customer, product, material, and status filters plus CSV, Excel (`.xlsx`), and PDF exports.

## 4. Technology Stack & Justification

| Layer | Technology | Justification |
|---|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts | Strong typing, responsive mobile/desktop UI, clean data caching, and PWA support |
| Backend | Python, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2 | Rapid, type-safe REST APIs, ORM parameterization against SQLi, atomic transactions |
| Auth | PyJWT + Argon2 (`argon2-cffi`) | Memory-hard password hashing and stateless bearer auth |
| Database | PostgreSQL 16 | ACID transactions, `CHECK` constraints, `SELECT ... FOR UPDATE` row locking |
| Exports | ReportLab (PDF), openpyxl + pandas (Excel/CSV) | Deterministic tax invoices and formatted audit exports |
| Testing & Infra | pytest, httpx, Docker Compose | Reproducible test suite and single-command local stack |

## 5. Architecture

- **Frontend (`frontend/`)**: Role-scoped navigation in `AppShell`, 15 role-protected pages (`OwnerDashboardPage`, `SalesmanOrderPage`, `OrdersAdminPage`, `InvoicesDispatchPage`, `PaymentsPage`, `ProductionPage`, `BomPage`, `PurchasesPage`, `InventoryPage`, `MastersPage`, `ReportsPage`, `AuditLogsPage`, `UsersPage`, `SettingsPage`, `LoginPage`), 14 reusable UI components, `vercel.json` SPA rewrites, PWA manifest + Service Worker (`public/manifest.webmanifest`, `public/sw.js`), and IndexedDB queue (`src/utils/offlineOrders.ts`).
- **Backend (`backend/app/`)**: Layered architecture separating `models/` (SQLAlchemy ORM), `schemas/` (Pydantic v2), `services/` (pure business & ledger logic), `api/routes/` (RBAC-guarded HTTP controllers), `alembic/versions/` (`0001`–`0003`), and `seeds/` (deterministic benchmark runner).

## 6. Database Schema

Core normalized tables:
- **Auth:** `roles`, `users` (with Admin/Owner CRUD, password reset, active/inactive toggle, and login/logout audit trail)
- **Masters:** `business_settings`, `units`, `gst_rates`, `product_categories`, `products`, `raw_materials`, `packaging_materials`, `customers`, `suppliers`, `price_lists`
- **Inventory:** `stock_movements`, `stock_balances`, `stock_batches`, `stock_adjustments`
- **Purchases:** `purchases`, `purchase_items`
- **Production:** `boms`, `bom_items`, `production_runs`, `production_material_issues`, `production_outputs`, `production_expenses`
- **Sales & Finance:** `orders`, `order_items`, `invoices`, `invoice_items`, `dispatches`, `dispatch_items`, `payments`, `payment_allocations`, `expenses`, `credit_notes`
- **Audit:** `audit_logs`

## 7. ER Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ CUSTOMERS : manages
    CUSTOMERS ||--o{ ORDERS : places
    GST_RATES ||--o{ PRODUCTS : classifies
    PRODUCTS ||--o{ BOMS : versions
    BOMS ||--|{ BOM_ITEMS : lines
    PRODUCTION_RUNS ||--|{ PRODUCTION_MATERIAL_ISSUES : issues
    PRODUCTION_RUNS ||--o{ PRODUCTION_EXPENSES : allocates
    ORDERS ||--o| INVOICES : generates
    INVOICES ||--o{ DISPATCHES : fulfils
    PAYMENTS ||--|{ PAYMENT_ALLOCATIONS : settles
    INVOICES ||--o{ PAYMENT_ALLOCATIONS : receives
    STOCK_MOVEMENTS }o--|| STOCK_BALANCES : reconciles
```

## 8. Installation & Deployment Instructions

### Single-Command Docker Compose Startup
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API & Swagger: `http://localhost:8000/docs`

### Local Development Commands
```bash
# Backend
cd backend
python -m venv .venv
.venv\Scripts\activate      # or source .venv/bin/activate
pip install -r requirements.txt
# If PostgreSQL is not running locally, set DATABASE_URL=sqlite:///./factoryflow_local.db in .env
alembic upgrade head
python -m app.seeds.benchmark_seed
uvicorn app.main:app --reload --port 8000

# Frontend (on Windows PowerShell, use npm.cmd instead of npm if scripts are restricted)
cd frontend
npm install
npm run dev
```

### Production Build & Cloud Deployment
- **Frontend Production Build:** `cd frontend && npm run build`
- **Vercel (Frontend):** Connect GitHub repo `229003021-spec/Order_Audit_System`, set Root Directory to `frontend` (uses `frontend/vercel.json` SPA rewrites), and set `VITE_API_URL=https://factoryflow-api.onrender.com/api/v1`.
- **Render + PostgreSQL / Supabase (Backend):** Go to Render → **New Blueprint** → select `229003021-spec/Order_Audit_System` (`render.yaml` provisions `factoryflow-pg` PostgreSQL + `factoryflow-api` FastAPI, runs Alembic migrations, seeds benchmark data, and configures CORS). `config.py` and `alembic/env.py` automatically normalize `postgres://` and `postgresql://` URLs to `postgresql+psycopg://`.
- **GitHub Pages (Static PWA):** Set **Settings → Variables → Actions → `VITE_API_URL`** to your Render API URL, then enable **Settings → Pages → Source: GitHub Actions**. `.github/workflows/deploy-pages.yml` builds and publishes to `https://229003021-spec.github.io/Order_Audit_System/`.

### API Documentation
- Interactive OpenAPI / Swagger UI: `http://localhost:8000/docs` (ReDoc: `http://localhost:8000/redoc`).
- Core `/api/v1` endpoints: `/auth` (login, logout, me, roles, users CRUD), `/masters` (units, categories, gst-rates, products, raw-materials, packaging-materials, customers, suppliers, price-lists), `/inventory`, `/purchases`, `/boms`, `/production`, `/orders`, `/invoices`, `/dispatches`, `/payments`, `/reports`, `/dashboard/owner`, `/audit-logs`, `/settings`.

### Database Backup & Restore (PostgreSQL)
```bash
# Backup
docker exec factoryflow-db pg_dump -U factoryflow factoryflow > factoryflow_backup.sql

# Restore
cat factoryflow_backup.sql | docker exec -i factoryflow-db psql -U factoryflow -d factoryflow
```

## 9. Environment Variables

See [`.env.example`](file:///c:/Users/Arvind/OneDrive/Documents/Order%20Audit%20System/.env.example):
- `DATABASE_URL` — PostgreSQL SQLAlchemy connection URL
- `SECRET_KEY` — JWT signing secret
- `ACCESS_TOKEN_EXPIRE_MINUTES` — Token TTL (default `480`)
- `APP_ENV` — `development` or `production`
- `ALLOW_DEMO_RESET` — Must be `false` in production; guards destructive seed resets
- `CORS_ORIGINS` — Comma-separated allowed frontend origins

## 10. Demo Accounts (Password: `Demo@123`)

| Username | Role | Scope |
|---|---|---|
| `salesman_a` | `SALESMAN` | Assigned to Retailer A (Tamil Nadu) |
| `salesman_b` | `SALESMAN` | Assigned to Distributor B (Karnataka) |
| `admin` | `ADMIN` | Masters, Purchases, Order Approval, GST Invoicing, Dispatch, Payments |
| `production` | `PRODUCTION` | BOMs, Production Runs, Consumption/Wastage, Costing |
| `auditor` | `AUDITOR` | Read-only 16 Reports, Exports (CSV/XLSX/PDF), Audit Logs |
| `owner` | `OWNER` | Owner Dashboard, Operational Reports, Business Settings |

## 11–13. Benchmark Execution, Expected vs Actual Results

To seed safely (only if empty):
```bash
python -m app.seeds.benchmark_seed
```
To explicitly wipe and replay the benchmark (never use in production):
```bash
python -m app.seeds.benchmark_seed --reset --confirm-destroy-demo-data
```

| Metric | Expected | Actual Verified (`pytest`) |
|---|---|---|
| Flour Closing | `120 kg` (`₹43.125/kg`) | `120.0000 kg` (`43.125000`) |
| Cooking Oil Closing | `19.5 litres` | `19.5000 litres` |
| Spice Mix Closing | `3.8 kg` | `3.8000 kg` |
| 200 g Pouches Closing | `306 pieces` (`188` good + `6` damaged) | `306.0000 pieces` |
| Cartons Closing | `21 pieces` | `21.0000 pieces` |
| FG After Production / Dispatch | `238` / `88 packets` | `238` / `88.0000 packets` |
| Yield Variance / Oil Variance | `-6%` / `+5%` | `-6.00%` / `+5.00%` (alerts raised) |
| Production Cost / Cost per Packet | `₹5,855` / `₹31.14` | `₹5,855.00` / `₹31.14` |
| Retailer A Invoice (Taxable / CGST / SGST / Total) | `₹7,500` / `₹187.50` / `₹187.50` / `₹7,875` | `7500.00` / `187.50` / `187.50` / `7875.00` |
| Retailer A Outstanding | `₹3,875` | `3875.00` |
| Distributor B Order Shortage | `32 packets` (blocked) | `32.0000` (HTTP `409`) |

## 14. Inventory Calculation Logic

`Closing Stock = Opening Stock + Receipts - Issues + Adjustments`. All entries write to `stock_movements` in base units (`g`, `ml`, `piece`, `packet`) and update `stock_balances` under row locks (`FOR UPDATE` in PostgreSQL) with a DB `CHECK (quantity_on_hand >= 0)` constraint. `stock_batches` tracks batch numbers and expiry dates for FEFO deductions.

## 15. BOM & Production Logic

Each `BOM` belongs to a product and version (`v1.0`, `v2.0`). Scaling multiplies `standard_quantity * batch_multiplier`. Posting atomically validates raw & packaging availability, deducts actual consumption and damaged packaging separately, calculates variances (`(actual - planned)/planned * 100`), flags alerts beyond `±3%`, credits finished goods, and records audit logs. Posted runs are immutable; corrections use documented reversals.

## 16. Costing Methodology

- **Materials:** Weighted-average valuation updated on every receipt (`(old_val + receipt_val) / new_qty`). Issues use current weighted-average cost per base unit.
- **Overheads:** Labour, gas/power, and other overheads are allocated 100% directly to the corresponding `production_run_id`.
- **Unit Cost & Margin:** `Total Production Cost / Actual Good Output`. Margin = `Selling Price Before Tax - Cost per Good Packet` (GST excluded).
- **Rounding:** `Decimal` arithmetic (`Numeric(14,2)` currency, `Numeric(16,6)` unit rates) with `ROUND_HALF_UP`.

## 17. GST Assumptions

- Prototype tax logic splits `5%` GST into `2.5% CGST + 2.5% SGST` when customer state matches factory state (`Tamil Nadu / 33`), or `5% IGST` otherwise.
- Sequential financial-year numbering (`FF/2026-27/0001`).
- **Disclaimer:** This is an educational ERP prototype, not an official NIC/GSTN e-Invoice or GSTR-1 filing integration.

## 18–20. Implemented Features, Verification Notes & Future Improvements

- **Implemented:** Full backend API (14 route modules, 16 services), 5-role RBAC + Admin/Owner User Management CRUD (`POST/PATCH /auth/users`, `POST /auth/logout` audit), Alembic migrations (`0001`–`0003` including `gst_rates` master), benchmark seed, all 16 reports + CSV/XLSX/PDF exports, ReportLab invoice PDFs, FEFO batches, maker-checker stock adjustments, multi-item orders, partial dispatch, explicit invoice payment allocation, PWA + IndexedDB offline salesman queue, and full React + TypeScript UI.
- **Verified in this environment:** Backend `pytest -v` (**17 passed** against SQLite fallback including Alembic upgrade/downgrade and full Murukku 200 g benchmark), frontend `tsc -b && vite build` (0 errors), and live local FastAPI + Vite dev servers verified against `factoryflow_local.db`.
- **Pending local Docker/PostgreSQL runtime:** Docker Desktop daemon was not running on this Windows host during verification, so live `docker compose up` against PostgreSQL 16 should be verified once Docker Desktop or a managed PostgreSQL (Render/Supabase) URL is connected.
- **Future Improvements:** E-Waybill / NIC IRN integration, barcode/QR batch scanning on shop floor, automated purchase reorder suggestions, and Playwright browser E2E suite.
