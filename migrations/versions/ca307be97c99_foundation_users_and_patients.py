"""Foundation users and patients

Revision ID: ca307be97c99
Revises:
Create Date: 2026-12-04 22:40:30.312068

"""

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "ca307be97c99"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Revisada: tipus físic estable; UTCInstant fa la conversió a la capa ORM.
    op.create_table(
        "user",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("phone", sa.String(length=16), nullable=True),
        sa.Column("birth_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.CheckConstraint(
            "role != 'DOCTOR' OR (phone IS NOT NULL AND length(trim(phone)) > 0)",
            name=op.f("ck_user_doctor_phone_required"),
        ),
        sa.CheckConstraint("role IN ('PATIENT', 'DOCTOR')", name=op.f("ck_user_role")),
        sa.CheckConstraint("email = lower(email)", name=op.f("ck_user_email_normalized")),
        sa.CheckConstraint("length(trim(name)) > 0", name=op.f("ck_user_name_not_empty")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user")),
        sa.UniqueConstraint("email", name=op.f("uq_user_email")),
    )
    op.create_table(
        "patient",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("doctor_id", sa.Integer(), nullable=False),
        sa.Column(
            "consent_granted",
            sa.Boolean(create_constraint=True, name="consent_boolean"),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "monitoring_active",
            sa.Boolean(create_constraint=True, name="monitoring_boolean"),
            server_default="0",
            nullable=False,
        ),
        sa.CheckConstraint(
            "monitoring_active = 0 OR consent_granted = 1", name=op.f("ck_patient_consent_required")
        ),
        sa.CheckConstraint("user_id != doctor_id", name=op.f("ck_patient_different_doctor")),
        sa.ForeignKeyConstraint(["doctor_id"], ["user.id"], name=op.f("fk_patient_doctor_id_user")),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], name=op.f("fk_patient_user_id_user")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_patient")),
        sa.UniqueConstraint("user_id", name=op.f("uq_patient_user_id")),
    )


def downgrade():
    op.drop_table("patient")
    op.drop_table("user")
