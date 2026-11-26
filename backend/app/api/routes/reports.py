from datetime import date
from typing import Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.auth import User
from app.services.export_service import export_report_csv, export_report_excel, export_report_pdf
from app.services.report_service import build_report

router = APIRouter(prefix="/reports", tags=["Reports"])

PRODUCTION_REPORTS = {
    "production_report",
    "planned_vs_actual_consumption",
    "yield_and_wastage",
    "production_costing",
    "raw_material_stock",
    "packaging_stock",
    "finished_goods_stock",
    "stock_ledger",
}


def _check_report_access(actor: User, report_key: str) -> None:
    role = actor.role.name
    if role in ("ADMIN", "AUDITOR", "OWNER"):
        return
    if role == "PRODUCTION" and report_key in PRODUCTION_REPORTS:
        return
    raise HTTPException(status_code=403, detail=f"Role '{role}' cannot access report '{report_key}'")


@router.get("/{report_key}")
def get_report(
    report_key: str,
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    product_id: Optional[int] = Query(default=None),
    material_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER", "PRODUCTION")),
):
    _check_report_access(actor, report_key)
    try:
        return build_report(
            db,
            report_key,
            start_date=start_date,
            end_date=end_date,
            customer_id=customer_id,
            product_id=product_id,
            material_id=material_id,
            status=status,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/{report_key}/export")
def export_report(
    report_key: str,
    format: Literal["csv", "xlsx", "pdf"] = Query(default="csv"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    product_id: Optional[int] = Query(default=None),
    material_id: Optional[int] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("ADMIN", "AUDITOR", "OWNER", "PRODUCTION")),
):
    _check_report_access(actor, report_key)
    try:
        report = build_report(
            db,
            report_key,
            start_date=start_date,
            end_date=end_date,
            customer_id=customer_id,
            product_id=product_id,
            material_id=material_id,
            status=status,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    meta = report.get("metadata")
    if format == "csv":
        data = export_report_csv(report["columns"], report["rows"])
        return Response(
            content=data,
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{report_key}.csv"'},
        )
    if format == "xlsx":
        data = export_report_excel(report["title"], report["columns"], report["rows"], metadata=meta)
        return Response(
            content=data,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{report_key}.xlsx"'},
        )
    data = export_report_pdf(report["title"], report["columns"], report["rows"], metadata=meta)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{report_key}.pdf"'},
    )
