from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import DuplicateRequestError, NotFoundError, PermissionDeniedError, ValidationError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import Role, User
from app.schemas.all import LoginRequest, RoleOut, TokenResponse, UserCreate, UserOut, UserUpdate
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        role_name=user.role.name if user.role else "",
        is_active=user.is_active,
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    uname = payload.username.strip().lower()
    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(func.lower(User.username) == uname, User.is_active.is_(True))
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")

    token = create_access_token(
        subject=str(user.id),
        role=user.role.name,
        extra={"username": user.username},
    )
    return TokenResponse(access_token=token, user=_user_out(user))


@router.post("/logout")
def logout(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    log_audit(
        db,
        user_id=current_user.id,
        action="USER_LOGOUT",
        entity_type="USER",
        entity_id=current_user.id,
        new_values={"username": current_user.username},
    )
    db.commit()
    return {"status": "logged_out"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return _user_out(current_user)


@router.get("/roles", response_model=list[RoleOut])
def list_roles(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OWNER")),
):
    return db.query(Role).order_by(Role.id.asc()).all()


@router.get("/users", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles("ADMIN", "OWNER", "AUDITOR")),
):
    users = db.query(User).options(joinedload(User.role)).order_by(User.id.asc()).all()
    return [_user_out(u) for u in users]


@router.post("/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OWNER")),
):
    role_name = payload.role_name.strip().upper()
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        raise ValidationError(f"Unknown role '{payload.role_name}'")

    actor_role = current_user.role.name if current_user.role else ""
    if role.name == "OWNER" and actor_role != "OWNER":
        raise PermissionDeniedError("Only an Owner can create an Owner account")

    if db.query(User).filter(func.lower(User.username) == payload.username).first():
        raise DuplicateRequestError(f"Username '{payload.username}' already exists")

    if db.query(User).filter(func.lower(User.email) == payload.email).first():
        raise DuplicateRequestError(f"Email '{payload.email}' already exists")

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        password_hash=hash_password(payload.password),
        role_id=role.id,
        is_active=payload.is_active,
    )
    db.add(user)
    db.flush()

    log_audit(
        db,
        user_id=current_user.id,
        action="USER_CREATED",
        entity_type="USER",
        entity_id=user.id,
        new_values={
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role_name": role.name,
            "is_active": user.is_active,
        },
    )
    db.commit()
    db.expire(user)
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).first()
    return _user_out(user)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("ADMIN", "OWNER")),
):
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if not user:
        raise NotFoundError("User not found")

    actor_role = current_user.role.name if current_user.role else ""
    target_role_name = user.role.name if user.role else ""
    if target_role_name == "OWNER" and actor_role != "OWNER":
        raise PermissionDeniedError("Only an Owner can modify an Owner account")

    if user.id == current_user.id and payload.is_active is False:
        raise ValidationError("You cannot deactivate your own account")

    previous_values = {
        "email": user.email,
        "full_name": user.full_name,
        "role_name": target_role_name,
        "is_active": user.is_active,
    }

    if payload.email is not None and payload.email != user.email.lower():
        if db.query(User).filter(func.lower(User.email) == payload.email, User.id != user.id).first():
            raise DuplicateRequestError(f"Email '{payload.email}' already exists")
        user.email = payload.email

    if payload.full_name is not None:
        user.full_name = payload.full_name

    new_role_name = target_role_name
    if payload.role_name is not None:
        requested_role = payload.role_name.strip().upper()
        if user.id == current_user.id and requested_role != target_role_name:
            raise ValidationError("You cannot change your own role")
        if requested_role == "OWNER" and actor_role != "OWNER":
            raise PermissionDeniedError("Only an Owner can assign the Owner role")
        role = db.query(Role).filter(Role.name == requested_role).first()
        if not role:
            raise ValidationError(f"Unknown role '{payload.role_name}'")
        user.role_id = role.id
        user.role = role
        new_role_name = role.name

    if payload.is_active is not None:
        user.is_active = payload.is_active

    password_reset = False
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
        password_reset = True

    log_audit(
        db,
        user_id=current_user.id,
        action="USER_UPDATED",
        entity_type="USER",
        entity_id=user.id,
        previous_values=previous_values,
        new_values={
            "email": user.email,
            "full_name": user.full_name,
            "role_name": new_role_name,
            "is_active": user.is_active,
            "password_reset": password_reset,
        },
    )
    db.commit()
    db.expire(user)
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user.id).first()
    return _user_out(user)
