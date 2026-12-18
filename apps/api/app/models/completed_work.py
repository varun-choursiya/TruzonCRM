from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import (
    Base,
    JSONType,
    OrganizationScopedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
)


class CompletedWork(Base, UUIDPrimaryKeyMixin, OrganizationScopedMixin, TimestampMixin):
    __tablename__ = "completed_works"

    lead_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("leads.id", ondelete="SET NULL"), index=True, nullable=True
    )
    customer_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("customers.id", ondelete="SET NULL"), index=True, nullable=True
    )
    customer_name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    assigned_employee_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    team_members: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Do not assume imported "Done" entries are installations unless confirmed.
    work_type: Mapped[str] = mapped_column(String(64), default="unspecified", nullable=False)
    completion_date: Mapped[date | None] = mapped_column(Date, index=True, nullable=True)
    completion_status: Mapped[str] = mapped_column(String(64), default="Done", nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    verified_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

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
