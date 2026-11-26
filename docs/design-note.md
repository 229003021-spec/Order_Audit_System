# FactoryFlow ERP — Two-Page Design Note

**Project:** FactoryFlow — Integrated Order-to-Audit ERP for a Small Food Manufacturer  
**Institution:** Centre for Digital Infrastructure, NIT Tiruchirappalli  

---

## 1. System Architecture & Database Relationships

FactoryFlow implements a normalized, transactionally consistent PostgreSQL schema managed via SQLAlchemy 2.0 and Alembic migrations:

- **Authentication & RBAC (`roles`, `users`)**: 5 roles (`SALESMAN`, `ADMIN`, `PRODUCTION`, `AUDITOR`, `OWNER`) enforced on every FastAPI route via JWT bearer verification and Argon2 password hashes.
- **Master Data (`units`, `products`, `raw_materials`, `packaging_materials`, `customers`, `suppliers`, `price_lists`, `business_settings`)**: Soft-deletable masters with base-unit references and state codes for GST place-of-supply.
- **Order-to-Cash (`orders` → `order_items` → `invoices` → `invoice_items` → `dispatches` → `payments` → `payment_allocations` / `credit_notes`)**: Enforces `DRAFT → SUBMITTED → APPROVED → INVOICED → DISPATCHED` workflow, server-side price validation, stock checks before approval, sequential FY invoice numbering, partial dispatches, and due-date receivables ageing (`0–30`, `31–60`, `61–90`, `90+` days).
- **Procure-to-Produce (`purchases` → `boms` → `production_runs` → `production_material_issues` → `production_outputs` → `production_expenses`)**: Versioned recipes isolate historical runs from future pack-size changes (e.g. `200 g` vs `500 g`).

```mermaid
erDiagram
    USERS ||--o{ ORDERS : submits
    CUSTOMERS ||--o{ ORDERS : places
    PRODUCTS ||--o{ BOMS : versioned_by
    BOMS ||--|{ BOM_ITEMS : specifies
    PRODUCTION_RUNS ||--|{ PRODUCTION_MATERIAL_ISSUES : consumes
    PRODUCTION_RUNS ||--o{ PRODUCTION_EXPENSES : allocates
    ORDERS ||--o| INVOICES : billed_as
    INVOICES ||--o{ DISPATCHES : fulfilled_by
    PAYMENTS ||--|{ PAYMENT_ALLOCATIONS : allocates
    STOCK_MOVEMENTS }o--|| STOCK_BALANCES : reconciles
```

## 2. Stock Ledger & FEFO Batch Architecture

Direct stock balance edits are prohibited. Every receipt, issue, dispatch, damage, or adjustment appends an immutable row to `stock_movements` in base units (`g`, `ml`, `piece`, `packet`) and atomically updates `stock_balances` using `SELECT ... FOR UPDATE` row locking in PostgreSQL and a `CHECK (quantity_on_hand >= 0)` constraint:

$$\text{Closing Stock} = \text{Opening Stock} + \text{Receipts} - \text{Issues} + \text{Adjustments}$$

`stock_batches` tracks batch numbers and expiry dates, deducting issues in **FEFO (First Expiry, First Out)** order. Production users submit `PENDING` stock adjustments requiring `ADMIN`/`OWNER` approval before posting to the ledger.

## 3. BOM Consumption, Variances & Weighted-Average Costing

1. **Unit Conversion & Precision**: All financial amounts use `Decimal` (`Numeric(14,2)`), and unit rates use `Numeric(16,6)` with `ROUND_HALF_UP`. Incompatible unit conversions (`kg → ml`, `piece → packet`) are rejected.
2. **Weighted-Average Valuation**: Each receipt recomputes `avg_unit_cost = (prev_value + receipt_value) / new_qty`. Benchmark Flour: `((100 × 42) + (60 × 45)) / 160 = ₹43.125/kg` (`₹0.043125/g`).
3. **Variances (`±3%` default tolerance)**:
   - $\text{Consumption Variance \%} = \frac{\text{Actual} - \text{Planned}}{\text{Planned}} \times 100$ (Oil: $\frac{10.5 - 10}{10} \times 100 = +5.00\%$ alert)
   - $\text{Yield Variance \%} = \frac{\text{Good Output} - \text{Expected}}{\text{Expected}} \times 100$ (Output: $\frac{188 - 200}{200} \times 100 = -6.00\%$ alert)
4. **Overhead Allocation & Unit Cost**: Labour (`₹1,200`) and Gas/Power (`₹600`) allocate directly to the `production_run_id`. Material & packaging (`₹1,725 + ₹1,470 + ₹240 + ₹485 + ₹135 = ₹4,055`) + overheads (`₹1,800`) = `₹5,855.00` across `188` good packets = **`₹31.14` / packet** (margin `₹50.00 - ₹31.14 = ₹18.86`, excluding GST).

## 4. Transaction Consistency & Concurrency Controls

- **Atomic Production Posting**: Material validation, raw/packaging issues, damaged pouch deductions, output receipts, costing, and `audit_logs` commit together or roll back completely on error.
- **Idempotency & Immutability**: `idempotency_key` unique constraints prevent duplicate orders (offline PWA sync) and duplicate production runs. Posted runs, purchases, and invoices are immutable; corrections use documented reversals and Credit Notes.
