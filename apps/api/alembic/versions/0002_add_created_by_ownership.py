"""Add created_by ownership columns to completed_works and travel_logs

Revision ID: 0002_add_created_by_ownership
Revises: 0001_initial_schema
Create Date: 2026-12-18

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_created_by_ownership"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "completed_works",
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_completed_works_created_by", "completed_works", ["created_by"])

    op.add_column(
        "travel_logs",
        sa.Column(
            "created_by",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_travel_logs_created_by", "travel_logs", ["created_by"])


def downgrade() -> None:
    op.drop_index("ix_travel_logs_created_by", table_name="travel_logs")
    op.drop_column("travel_logs", "created_by")
    op.drop_index("ix_completed_works_created_by", table_name="completed_works")
    op.drop_column("completed_works", "created_by")
