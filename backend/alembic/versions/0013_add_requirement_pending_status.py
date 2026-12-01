"""add requirement pending procurement status

Revision ID: 0013_add_requirement_pending_status
Revises: 0012_backfill_actual_price
"""
from alembic import op
import sqlalchemy as sa


revision = "0013_add_requirement_pending_status"
down_revision = "0012_backfill_actual_price"
branch_labels = None
depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    exists = connection.execute(sa.text(
        "SELECT 1 FROM reference_options WHERE category = 'procurement_status' AND code = 'Requirement Pending'"
    )).first()
    if exists:
        return
    connection.execute(sa.text(
        "UPDATE reference_options SET sort_order = sort_order + 1 WHERE category = 'procurement_status'"
    ))
    connection.execute(sa.text("""
        INSERT INTO reference_options (category, code, label_en, label_zh, sort_order, active, created_at, updated_at)
        VALUES ('procurement_status', 'Requirement Pending', 'Requirement Pending', '需求待确认', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
    """))


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(sa.text(
        "DELETE FROM reference_options WHERE category = 'procurement_status' AND code = 'Requirement Pending'"
    ))
    connection.execute(sa.text(
        "UPDATE reference_options SET sort_order = sort_order - 1 WHERE category = 'procurement_status' AND sort_order > 0"
    ))
