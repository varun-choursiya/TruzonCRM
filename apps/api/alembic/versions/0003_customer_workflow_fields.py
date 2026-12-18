"""Add customer quotation/visit/progress workflow fields

Revision ID: 0003_customer_workflow_fields
Revises: 0002_add_created_by_ownership
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_customer_workflow_fields"
down_revision: Union[str, None] = "0002_add_created_by_ownership"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("customers", sa.Column("required_kw", sa.Numeric(10, 2), nullable=True))
    op.add_column(
        "customers",
        sa.Column("quotation_sent", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "customers",
        sa.Column("site_visit_done", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "customers",
        sa.Column(
            "project_status",
            sa.String(length=64),
            nullable=False,
            server_default="quotation_visit",
        ),
    )


def downgrade() -> None:
    op.drop_column("customers", "project_status")
    op.drop_column("customers", "site_visit_done")
    op.drop_column("customers", "quotation_sent")
    op.drop_column("customers", "required_kw")
