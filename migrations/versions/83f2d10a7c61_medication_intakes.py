"""Medication intake results; preserve all phase 2 data.

Revision ID: 83f2d10a7c61
Revises: d77ba74eb6a0
"""

import sqlalchemy as sa
from alembic import op

revision = "83f2d10a7c61"
down_revision = "d77ba74eb6a0"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "medication_intake",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("prescription_id", sa.Integer(), nullable=False),
        sa.Column("revision_id", sa.Integer(), nullable=False),
        sa.Column("scheduled_date", sa.Date(), nullable=False),
        sa.Column("scheduled_minute", sa.Integer(), nullable=False),
        sa.Column("scheduled_at", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(12), server_default="NOT_RECORDED", nullable=False),
        sa.Column("taken_at", sa.BigInteger(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_medication_intake")),
        sa.UniqueConstraint(
            "prescription_id",
            "scheduled_date",
            "scheduled_minute",
            name=op.f("uq_medication_intake_prescription_id"),
        ),
        sa.ForeignKeyConstraint(
            ["revision_id", "prescription_id"],
            ["prescription_revision.id", "prescription_revision.prescription_id"],
            name=op.f("fk_medication_intake_revision_id_prescription_revision"),
        ),
        sa.ForeignKeyConstraint(
            ["revision_id", "scheduled_minute"],
            ["medication_schedule.revision_id", "medication_schedule.minute_of_day"],
            name=op.f("fk_medication_intake_revision_id_medication_schedule"),
        ),
        sa.CheckConstraint(
            "scheduled_minute >= 0 AND scheduled_minute < 1440",
            name=op.f("ck_medication_intake_minute_range"),
        ),
        sa.CheckConstraint(
            "status IN ('NOT_RECORDED','TAKEN')",
            name=op.f("ck_medication_intake_status"),
        ),
        sa.CheckConstraint(
            "(status = 'NOT_RECORDED' AND taken_at IS NULL) OR "
            "(status = 'TAKEN' AND taken_at IS NOT NULL AND taken_at >= scheduled_at)",
            name=op.f("ck_medication_intake_result"),
        ),
    )


def downgrade():
    op.drop_table("medication_intake")
