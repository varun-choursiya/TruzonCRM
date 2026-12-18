from datetime import date
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.organization import Organization
from app.models.pipeline import PipelineStage
from app.models.user import ApprovalStatus, User, UserRole

DEFAULT_PIPELINE_STAGES = [
    ("New", "new", 1, 10, "#64748b", False, False),
    ("Contacted", "contacted", 2, 20, "#0ea5e9", False, False),
    ("Meeting Scheduled", "meeting-scheduled", 3, 35, "#6366f1", False, False),
    ("Site Survey", "site-survey", 4, 50, "#8b5cf6", False, False),
    ("Quotation", "quotation", 5, 65, "#f59e0b", False, False),
    ("Loan Processing", "loan-processing", 6, 75, "#f97316", False, False),
    ("Meter Application", "meter-application", 7, 85, "#14b8a6", False, False),
    ("Installation", "installation", 8, 95, "#10b981", False, False),
    ("Completed", "completed", 9, 100, "#059669", True, True),
    ("Lost", "lost", 10, 0, "#ef4444", True, False),
]


def seed_initial_data(db: Session) -> Organization:
    """Idempotently seed default organization, pipeline stages, and owner user."""
    settings = get_settings()

    org = (
        db.query(Organization)
        .filter(Organization.slug == settings.DEFAULT_ORGANIZATION_SLUG)
        .first()
    )
    if not org:
        org = Organization(
            name=settings.DEFAULT_ORGANIZATION_NAME,
            slug=settings.DEFAULT_ORGANIZATION_SLUG,
            is_active=True,
        )
        db.add(org)
        db.flush()

    existing_stages = (
        db.query(PipelineStage)
        .filter(PipelineStage.organization_id == org.id)
        .count()
    )
    if existing_stages == 0:
        for name, slug, order, prob, color, is_term, is_won in DEFAULT_PIPELINE_STAGES:
            db.add(
                PipelineStage(
                    organization_id=org.id,
                    name=name,
                    slug=slug,
                    sort_order=order,
                    default_probability=prob,
                    color=color,
                    is_terminal=is_term,
                    is_won=is_won,
                    is_active=True,
                )
            )

    owner_email = settings.SEED_OWNER_EMAIL.strip().lower()
    owner = (
        db.query(User)
        .filter(User.organization_id == org.id, User.email == owner_email)
        .first()
    )
    if not owner:
        owner = User(
            organization_id=org.id,
            email=owner_email,
            full_name=settings.SEED_OWNER_NAME,
            phone=settings.SEED_OWNER_PHONE,
            password_hash=hash_password(settings.SEED_OWNER_PASSWORD),
            role=UserRole.OWNER.value,
            approval_status=ApprovalStatus.APPROVED.value,
            is_active=True,
            employee_code="TRZ-0001",
            department="Executive",
            designation="Owner",
            joining_date=date.today(),
        )
        db.add(owner)

    db.commit()
    return org
