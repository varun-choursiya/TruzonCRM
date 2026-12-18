from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, OrganizationScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin


class Customer(Base, UUIDPrimaryKeyMixin, OrganizationScopedMixin, TimestampMixin):
    __tablename__ = "customers"
    __table_args__ = (
        UniqueConstraint("organization_id", "customer_code", name="uq_customers_org_code"),
    )

    customer_code: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), index=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(32), nullable=False)
    secondary_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalized_phone: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(Text, nullable=True)
    area: Mapped[str | None] = mapped_column(String(120), nullable=True)
    city: Mapped[str | None] = mapped_column(String(120), nullable=True)
    customer_type: Mapped[str] = mapped_column(String(64), default="residential", nullable=False)
    required_kw: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    quotation_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    site_visit_done: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    project_status: Mapped[str] = mapped_column(String(64), default="quotation_visit", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    assigned_to: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True
    )
    created_by: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
