# FactoryFlow ERP — 8-Minute Demo Video Script

**Target Duration:** ~7 minutes 30 seconds  
**Precondition:** Start stack with `docker compose up --build` (auto-runs Alembic migrations and seeds clean/benchmark state, or run `python -m app.seeds.benchmark_seed --reset --confirm-destroy-demo-data`).

---

### 0:00 – 0:45 | Introduction & Architecture Overview
- Show Login screen (`http://localhost:5173`). Explain FactoryFlow's goal: eliminating disconnected spreadsheets in a small food factory using a single ledger-backed PostgreSQL ERP.
- Highlight the 5 RBAC roles (`SALESMAN`, `ADMIN`, `PRODUCTION`, `AUDITOR`, `OWNER`) and click **Owner** quick-fill demo login (`owner / Demo@123`).

### 0:45 – 1:45 | Owner Executive Dashboard
- Walk through KPIs: Period Sales (`₹7,875.00`), Pending Approvals (`1`), Cost per Good Packet (`₹31.14`), Customer Outstanding (`₹3,875.00`), Raw Material (`₹5,175.00` / `120 kg` Flour + Oil + Spice), Packaging Stock, Finished Goods (`88 packets`), Recharts trends, and Production Variance Alerts (`Oil +5%`, `Yield -6%`).

### 1:45 – 3:00 | Inventory Ledger, FEFO Batches & Purchases
- Open **Inventory Ledger** (`120 kg` Flour @ `₹43.125/kg`, `19.5 L` Oil, `3.8 kg` Spice, `306` pouches, `21` cartons, `88` FG packets) and verify `Ledger Reconciled = OK`.
- Show **Batches (FEFO)** tab and **Stock Ledger** source-document traceability (`OPENING_BALANCE`, `PURCHASE`, `PRODUCTION_RUN`, `DISPATCH`).
- Open **Purchases** to show the `60 kg @ ₹45/kg` flour receipt that updated weighted-average rate from `₹42` to `₹43.125`.

### 3:00 – 4:15 | BOM & Production Costing
- Open **Bills of Materials** (`Murukku 200 g v1.0`).
- Open **Production Runs**: walk through `188` good packets, `6` damaged pouches (`₹485` total pouch cost), `9` cartons (`₹135`), `-6%` yield variance alert, `+5%` oil variance alert, `₹1,200` labour + `₹600` gas/power = `₹5,855` total (`₹31.14/packet`).

### 4:15 – 5:45 | Salesman Mobile / Offline PWA & Admin Approval
- Log in as `salesman_a` (mobile viewport). Demonstrate creating an order; toggle browser DevTools **Offline** mode, submit an order, refresh the page (IndexedDB + Service Worker persistence), reconnect, and show automatic single-submit sync via idempotency key.
- Log in as `admin` -> **Orders & Approvals**: show Distributor B's `120`-packet order displaying the red shortage badge (`Available: 88, Short: 32`) and click **Approve** to show server-side stock block (`409`).

### 5:45 – 6:45 | GST Invoice PDF & Payments Ageing
- Open **Invoices & Dispatch**: preview Retailer A's invoice (`₹7,500 + ₹187.50 CGST + ₹187.50 SGST = ₹7,875.00`), click **PDF** to show generated ReportLab Tax Invoice.
- Open **Payments & Ageing**: show `₹4,000` NEFT payment and `₹3,875.00` outstanding in due-date ageing buckets.

### 6:45 – 7:30 | Auditor Reports, Exports & Audit Trail
- Log in as `auditor`: show read-only enforcement, filter **Reports & Exports** across all 16 reports, export CSV/Excel/PDF, and inspect **Audit Trail** showing every actor, timestamp, and before/after JSON diff.
