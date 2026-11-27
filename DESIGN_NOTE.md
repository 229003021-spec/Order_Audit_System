# FactoryFlow ERP — Two-Page Architecture & Design Note

**Project:** Integrated Order-to-Audit ERP for a Small Food Manufacturer  
**Institution:** Centre for Digital Infrastructure, NIT Tiruchirappalli  

---

## 1. System Architecture & Core Engines

FactoryFlow is organized around a strict **ledger-first, transactionally atomic** backend in FastAPI + SQLAlchemy + PostgreSQL and a responsive React + TypeScript frontend:

1. **Ledger-Based Inventory Engine (`inventory_service.py`)**:
   - Direct stock balance edits are prohibited. Every inventory change appends an immutable `stock_movements` row (`OPENING_STOCK`, `PURCHASE_RECEIPT`, `PRODUCTION_ISSUE`, `PRODUCTION_OUTPUT`, `SALES_DISPATCH`, `SALES_RETURN`, `PURCHASE_RETURN`, `STOCK_ADJUSTMENT`, `PACKAGING_DAMAGE`) and updates the reconciled `stock_balances` cache inside the same DB transaction using `SELECT ... FOR UPDATE` row locking on PostgreSQL.
   - `Closing Stock = Opening Stock + Receipts - Issues + Adjustments` is continuously verifiable via `ledger_reconciled_qty_base`.
   - Negative stock is blocked at the database (`CHECK (quantity_on_hand >= 0)`) and service layers (`InsufficientStockError`).

2. **Unit Conversion & Precision Engine (`unit_conversion.py`)**:
   - All quantities are stored in consistent base units (`g`, `ml`, `piece`, `packet`) using `Numeric(16, 4)`.
   - Monetary amounts use `Numeric(14, 2)` and weighted-average unit rates use `Numeric(16, 6)` (`Decimal` with `ROUND_HALF_UP`)—eliminating floating-point drift (e.g., `₹43.125/kg = ₹0.043125/g`).
   - Incompatible dimension conversions (`kg -> ml`, `piece -> packet` without packaging config) raise validation errors.

3. **Recipe / BOM & Atomic Production Posting (`bom_service.py`, `production_service.py`)**:
   - Versioned `boms` allow historical production runs to preserve the exact recipe active at creation time, and new pack variants (e.g. `500 g`) coexist cleanly.
   - Production posting validates material availability, issues raw/packaging materials, records damaged packaging separately, computes consumption and yield variances (`±3%` configurable tolerance), credits finished goods, computes weighted-average costing, and logs to `audit_logs` in a single atomic transaction. Idempotency keys prevent double-deduction on retries.

4. **GST Invoicing, Dispatch & Receivables (`gst_service.py`, `invoice_service.py`, `dispatch_service.py`, `payment_service.py`)**:
   - Place-of-supply comparison against factory state (`Tamil Nadu`, code `33`) splits GST into `CGST 2.5% + SGST 2.5%` (intra-state) or `IGST 5%` (inter-state).
   - Sequential financial-year invoice numbering (`FF/2026-27/0001`), ReportLab PDF tax invoices, partial/full dispatch tracking, invoice cancellation with Credit Notes, FIFO/explicit payment allocation, and 0–30 / 31–60 / 61–90 / 90+ day customer ageing.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ CUSTOMERS : manages
    USERS ||--o{ ORDERS : submits
    CUSTOMERS ||--o{ ORDERS : places
    CUSTOMERS ||--o{ INVOICES : billed_to
    CUSTOMERS ||--o{ PAYMENTS : pays
    GST_RATES ||--o{ PRODUCTS : classifies
    PRODUCTS ||--o{ BOMS : has_versions
    BOMS ||--|{ BOM_ITEMS : contains
    PRODUCTS ||--o{ PRODUCTION_RUNS : manufactures
    BOMS ||--o{ PRODUCTION_RUNS : uses
    PRODUCTION_RUNS ||--|{ PRODUCTION_MATERIAL_ISSUES : consumes
    PRODUCTION_RUNS ||--o{ PRODUCTION_EXPENSES : allocates
    SUPPLIERS ||--o{ PURCHASES : supplies
    PURCHASES ||--|{ PURCHASE_ITEMS : contains
    ORDERS ||--|{ ORDER_ITEMS : contains
    ORDERS ||--o| INVOICES : generates
    INVOICES ||--|{ INVOICE_ITEMS : lines
    INVOICES ||--o{ DISPATCHES : fulfils
    INVOICES ||--o{ CREDIT_NOTES : adjusts
    PAYMENTS ||--|{ PAYMENT_ALLOCATIONS : settles
    INVOICES ||--o{ PAYMENT_ALLOCATIONS : settled_by
    STOCK_MOVEMENTS }o--|| STOCK_BALANCES : reconciles
```

---

## 3. Benchmark Calculations & Documented Assumptions

### Benchmark Verification (Murukku 200 g)
- **Weighted-Average Flour Rate:** `((100 × 42) + (60 × 45)) / 160 = ₹43.125 / kg` (`₹0.043125 / g`)
- **Production Material & Packaging Cost:**
  - Flour: `40 kg × ₹43.125 = ₹1,725.00`
  - Cooking oil: `10.5 L × ₹140 = ₹1,470.00`
  - Spice mix: `1.2 kg × ₹200 = ₹240.00`
  - 200 g pouches: `(188 good + 6 damaged) × ₹2.50 = ₹485.00`
  - Cartons: `9 × ₹15 = ₹135.00`
  - Subtotal = `₹4,055.00`
- **Allocated Direct Overheads:** Labour `₹1,200.00` + Gas/Power `₹600.00` = `₹1,800.00`
- **Total Production Cost & Unit Cost:** `₹5,855.00 / 188 good packets = ₹31.1436... ≈ ₹31.14 / packet`
- **Variances (Tolerance ±3%):**
  - Oil consumption variance: `(10.5 - 10) / 10 × 100 = +5.00%` (Alert)
  - Yield variance: `(188 - 200) / 200 × 100 = -6.00%` (Alert)
- **Retailer A GST Invoice (Intra-State TN):** `150 × ₹50 = ₹7,500.00` taxable + `₹187.50 CGST` + `₹187.50 SGST` = `₹7,875.00`
- **Retailer A Outstanding:** `₹7,875.00 - ₹4,000.00 = ₹3,875.00`
- **Distributor B Stock Check:** Requested `120`, Available `88`, Shortage `32` (Approval blocked)

### Key Design Assumptions
1. **Overhead Allocation Rule:** Direct labour, gas/power, and production-specific overheads are allocated 100% directly to the corresponding `production_run_id` rather than pooled monthly.
2. **Damaged Packaging Costing:** Both good packaging consumed (`188` pouches) and damaged packaging (`6` pouches) are charged to the production batch cost (`194 × ₹2.50 = ₹485.00`).
3. **GST Compliance Scope:** This prototype calculates CGST/SGST/IGST splits, HSN codes, sequential FY numbering, and Credit Notes for academic/ERP evaluation; it is not integrated with NIC/GSTN e-Invoice IRN APIs.
4. **Gross Margin Calculation:** Calculated as `Selling Price Before Tax (₹50.00) - Cost per Good Packet (₹31.14) = ₹18.86`, excluding GST.
5. **Backorder Policy:** Controlled by `business_settings.allow_backorder` (defaults to `false`, blocking order approval on insufficient finished goods).

---

## 4. Implemented Features & Known Environment Verification Notes

### Implemented
- Complete FastAPI backend with 14 route modules, RBAC enforcement across all 5 roles, Admin/Owner User Management CRUD (`POST /auth/users`, `PATCH /auth/users/{id}`, `POST /auth/logout` audit), Argon2 password hashing, and JWT auth.
- Alembic migrations (`0001`–`0003` including `gst_rates` master) + deterministic `benchmark_seed.py`.
- All 16 accountant reports with date-range filtering, source-document traceability, and CSV / Excel / PDF exports.
- ReportLab GST tax invoice PDF generation.
- Full React + TypeScript + Tailwind UI with all 14 reusable components, Role-scoped navigation, Recharts owner dashboard, multi-item orders, partial dispatch, explicit invoice payment allocation, and IndexedDB offline order persistence for field salesmen.
- Docker Compose, Render (`render.yaml`), Vercel (`frontend/vercel.json`), and GitHub Pages (`.github/workflows/deploy-pages.yml`) deployment configurations.

### Verification Notes
- **Verified in this workspace:** Backend automated `pytest -v` (**17 passed** against SQLAlchemy + FastAPI `TestClient` covering unit conversions, RBAC, User CRUD, `gst_rates` CRUD, transaction rollback, idempotency, PDF/Excel/CSV export, migrations `0001`–`0003`, and end-to-end benchmark tests), frontend `npm run build` (`tsc -b && vite build`), and live local FastAPI + Vite dev servers.
- **Pending container check:** Docker Desktop daemon was not running on the host machine, so live `docker compose up` against PostgreSQL 16 should be run once Docker Desktop or a managed PostgreSQL instance (Render/Supabase) is started.
