"""Extend existing visits for patient requests without changing initial visits.

Revision ID: 91c4e6b28a30
Revises: 83f2d10a7c61
"""

import sqlalchemy as sa
from alembic import op

revision = "91c4e6b28a30"
down_revision = "83f2d10a7c61"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("medical_visit") as batch:
        batch.drop_index("uq_visit_scheduled")
        batch.drop_constraint(op.f("ck_medical_visit_status"), type_="check")
        batch.drop_constraint(op.f("ck_medical_visit_completion"), type_="check")
        batch.alter_column("scheduled_at", existing_type=sa.BigInteger(), nullable=True)
        batch.add_column(
            sa.Column("purpose", sa.String(12), nullable=False, server_default="INITIAL")
        )
        batch.add_column(sa.Column("reason", sa.String(12), nullable=True))
        batch.add_column(
            sa.Column("modality", sa.String(12), nullable=False, server_default="VIDEO")
        )
        batch.add_column(sa.Column("request_note", sa.Text(), nullable=True))
        batch.add_column(sa.Column("response_note", sa.Text(), nullable=True))
        batch.add_column(sa.Column("requested_at", sa.BigInteger(), nullable=True))
        batch.create_check_constraint(
            op.f("ck_medical_visit_status"), "status IN ('REQUESTED','SCHEDULED','COMPLETED')"
        )
        batch.create_check_constraint(
            op.f("ck_medical_visit_purpose"), "purpose IN ('INITIAL','FOLLOW_UP')"
        )
        batch.create_check_constraint(
            op.f("ck_medical_visit_modality"), "modality IN ('VIDEO','IN_PERSON')"
        )
        batch.create_check_constraint(
            op.f("ck_medical_visit_completion"),
            "(status = 'REQUESTED' AND scheduled_at IS NULL AND completed_at IS NULL) OR "
            "(status = 'SCHEDULED' AND scheduled_at IS NOT NULL AND completed_at IS NULL) OR "
            "(status = 'COMPLETED' AND scheduled_at IS NOT NULL AND completed_at IS NOT NULL)",
        )
        batch.create_check_constraint(
            op.f("ck_medical_visit_request_details"),
            "(purpose = 'INITIAL' AND status != 'REQUESTED' AND reason IS NULL "
            "AND requested_at IS NULL AND request_note IS NULL AND response_note IS NULL "
            "AND modality = 'VIDEO') OR "
            "(purpose = 'FOLLOW_UP' AND requested_at IS NOT NULL AND reason IS NOT NULL "
            "AND reason IN ('GENERAL','MEDICATION','UNWELL','OTHER') "
            "AND (status != 'REQUESTED' OR response_note IS NULL) "
            "AND (scheduled_at IS NULL OR scheduled_at > requested_at))",
        )
        batch.create_index(
            "uq_visit_scheduled",
            ["record_id"],
            unique=True,
            sqlite_where=sa.text("status = 'SCHEDULED' AND purpose = 'INITIAL'"),
        )


def downgrade():
    # Refuse to discard patient requests; restoring an older schema must be deliberate.
    if op.get_bind().scalar(
        sa.text("SELECT count(*) FROM medical_visit WHERE purpose='FOLLOW_UP'")
    ):
        raise RuntimeError("Hi ha sol·licituds de visita; no es poden eliminar amb un downgrade.")
    with op.batch_alter_table("medical_visit") as batch:
        batch.drop_index("uq_visit_scheduled")
        for name in ("status", "completion", "purpose", "modality", "request_details"):
            batch.drop_constraint(op.f(f"ck_medical_visit_{name}"), type_="check")
        for name in (
            "purpose",
            "reason",
            "modality",
            "request_note",
            "response_note",
            "requested_at",
        ):
            batch.drop_column(name)
        batch.alter_column("scheduled_at", existing_type=sa.BigInteger(), nullable=False)
        batch.create_check_constraint(
            op.f("ck_medical_visit_status"), "status IN ('SCHEDULED','COMPLETED')"
        )
        batch.create_check_constraint(
            op.f("ck_medical_visit_completion"),
            "(status = 'SCHEDULED' AND completed_at IS NULL) OR "
            "(status = 'COMPLETED' AND completed_at IS NOT NULL)",
        )
        batch.create_index(
            "uq_visit_scheduled",
            ["record_id"],
            unique=True,
            sqlite_where=sa.text("status = 'SCHEDULED'"),
        )
