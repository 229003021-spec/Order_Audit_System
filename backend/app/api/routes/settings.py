from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.auth import User
from app.schemas.all import BusinessSettingOut, BusinessSettingUpdate
from app.services.audit_service import log_audit
from app.services.gst_service import get_business_settings
from app.seeds.benchmark_seed import reset_database, seed_benchmark_data

router = APIRouter(prefix="/settings", tags=["Settings"])


@router.get("", response_model=BusinessSettingOut)
def get_settings_endpoint(db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    setting = get_business_settings(db)
    db.commit()
    return setting


@router.patch("", response_model=BusinessSettingOut)
def update_settings_endpoint(
    payload: BusinessSettingUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles("OWNER")),
):
    setting = get_business_settings(db)
    prev = {
        "variance_tolerance_pct": str(setting.variance_tolerance_pct),
        "allow_backorder": setting.allow_backorder,
        "current_financial_year": setting.current_financial_year,
    }
    updates = payload.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(setting, k, v)
    db.flush()
    log_audit(
        db,
        user_id=actor.id,
        action="SETTINGS_UPDATED",
        entity_type="BusinessSetting",
        entity_id=setting.id,
        previous_values=prev,
        new_values=updates,
    )
    db.commit()
    db.refresh(setting)
    return setting


@router.post("/seed-benchmark")
def reset_and_seed(
    confirm_destroy_demo_data: bool = False,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("OWNER", "ADMIN")),
):
    import os
    from fastapi import HTTPException
    if os.environ.get("APP_ENV", "development").lower() == "production" and os.environ.get("ALLOW_DEMO_RESET", "").lower() != "true":
        raise HTTPException(
            status_code=403,
            detail="Demo database reset is disabled in production environment (APP_ENV=production).",
        )
    if not confirm_destroy_demo_data:
        raise HTTPException(
            status_code=400,
            detail="WARNING: This action destroys all existing data. Pass confirm_destroy_demo_data=true to proceed.",
        )
    reset_database(db)
    refs = seed_benchmark_data(db, run_operations=True)
    return {"status": "seeded", "refs": refs}
