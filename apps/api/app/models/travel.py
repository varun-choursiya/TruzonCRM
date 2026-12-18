from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    Base,
    JSONType,
    OrganizationScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class TravelLog(Base, UUIDPrimaryKeyMixin, OrganizationScopedMixin, TimestampMixin):
    __tablename__ = "travel_logs"
    __table_args__ = (
        Index(
            "uq_travel_org_emp_date",
            "organization_id",
            "employee_id",
            "travel_date",
            unique=True,
            postgresql_where=text("employee_id IS NOT NULL"),
            sqlite_where=text("employee_id IS NOT NULL"),
        ),
    )

    # Nullable only for imported historical rows that lack an employee column until admin assigns them.
    employee_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    travel_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    morning_odometer: Mapped[int] = mapped_column(Integer, nullable=False)
    evening_odometer: Mapped[int] = mapped_column(Integer, nullable=False)
    calculated_distance_km: Mapped[int] = mapped_column(Integer, nullable=False)
    reported_distance_km: Mapped[int | None] = mapped_column(Integer, nullable=True)

    is_zero_reading: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    has_distance_discrepancy: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    approval_status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rejection_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    needs_admin_review: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    raw_import_data: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    import_batch_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("import_batches.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )


class PetrolRateConfig(Base, UUIDPrimaryKeyMixin, OrganizationScopedMixin, TimestampMixin):
    __tablename__ = "petrol_rate_configs"

    rate_per_km: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    policy_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    requires_travel_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class PetrolReimbursement(Base, UUIDPrimaryKeyMixin, OrganizationScopedMixin, TimestampMixin):
    __tablename__ = "petrol_reimbursements"

    employee_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    travel_log_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("travel_logs.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    claim_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    approved_distance_km: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    # Snapshot historical rate at claim creation so updating global rate never alters old claims.
    rate_per_km_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    approval_status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    # Explicit separation: approving a claim must NEVER auto-mark it paid.
    payment_status: Mapped[str] = mapped_column(
        String(32), default="unpaid", index=True, nullable=False
    )
    approved_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    payment_reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
