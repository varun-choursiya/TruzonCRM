from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.models.organization import Organization
from app.models.user import ApprovalStatus, User, UserRole
from app.schemas.auth import (
    LoginRequest,
    ProfileUpdateRequest,
    SignupRequest,
    TokenResponse,
    UserOut,
)
from app.schemas.common import MessageResponse
from app.services.audit_service import record_audit_log
from app.utils.normalization import is_valid_phone, normalize_phone

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/signup", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def public_signup(payload: SignupRequest, request: Request, db: Session = Depends(get_db)):
    """Public employee registration. Always creates a pending employee account."""
    settings = get_settings()
    org = (
        db.query(Organization)
        .filter(Organization.slug == settings.DEFAULT_ORGANIZATION_SLUG, Organization.is_active.is_(True))
        .first()
    )
    if not org:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default organization is not configured.",
        )

    if not is_valid_phone(payload.phone):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid phone number (at least 10 digits).",
        )

    email = payload.email.strip().lower()
    existing = (
        db.query(User)
        .filter(User.organization_id == org.id, User.email == email)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        organization_id=org.id,
        email=email,
        full_name=payload.full_name.strip(),
        phone=normalize_phone(payload.phone) or payload.phone.strip(),
        password_hash=hash_password(payload.password),
        # Strictly locked on public registration; cannot self-assign admin/owner.
        role=UserRole.EMPLOYEE.value,
        approval_status=ApprovalStatus.PENDING.value,
        is_active=True,
        department=payload.department.strip() if payload.department else None,
        designation=payload.designation.strip() if payload.designation else None,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        organization_id=org.id,
        actor_id=user.id,
        action="user.signup",
        entity_type="user",
        entity_id=user.id,
        changes={"email": email, "approval_status": ApprovalStatus.PENDING.value},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate an approved, active user and issue a JWT access token."""
    settings = get_settings()
    org = (
        db.query(Organization)
        .filter(Organization.slug == settings.DEFAULT_ORGANIZATION_SLUG)
        .first()
    )
    if not org:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Organization not initialized.",
        )

    email = payload.email.strip().lower()
    user = (
        db.query(User)
        .filter(User.organization_id == org.id, User.email == email)
        .first()
    )
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated. Contact an administrator.",
        )

    if user.approval_status == ApprovalStatus.PENDING.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ACCOUNT_PENDING_APPROVAL",
        )

    if user.approval_status == ApprovalStatus.REJECTED.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="ACCOUNT_REJECTED",
        )

    user.last_login_at = datetime.now(timezone.utc)
    record_audit_log(
        db,
        organization_id=user.organization_id,
        actor_id=user.id,
        action="user.login",
        entity_type="user",
        entity_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        organization_id=user.organization_id,
        role=user.role,
    )
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserOut)
def update_my_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.phone is not None:
        if not is_valid_phone(payload.phone):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid phone number.",
            )
        current_user.phone = normalize_phone(payload.phone) or payload.phone.strip()
    if payload.department is not None:
        current_user.department = payload.department.strip() or None
    if payload.designation is not None:
        current_user.designation = payload.designation.strip() or None

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/logout", response_model=MessageResponse)
def logout(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    record_audit_log(
        db,
        organization_id=current_user.organization_id,
        actor_id=current_user.id,
        action="user.logout",
        entity_type="user",
        entity_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message="Logged out successfully.")
