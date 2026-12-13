"""prediksi

Tabel model_versi dan prediksi (PRD bagian 11 dan 5.10).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | Sequence[str] | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "model_versi",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "status",
            sa.Enum("antre", "berjalan", "selesai", "gagal", name="statuspelatihan"),
            nullable=False,
            server_default="antre",
        ),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("mulai_latih", sa.DateTime(), nullable=True),
        sa.Column("selesai_latih", sa.DateTime(), nullable=True),
        sa.Column("data_mulai", sa.Date(), nullable=True),
        sa.Column("data_sampai", sa.Date(), nullable=True),
        sa.Column("jumlah_data", sa.Integer(), nullable=True),
        sa.Column("parameter", sa.JSON(), nullable=True),
        sa.Column("metrik", sa.JSON(), nullable=True),
        sa.Column("path_berkas", sa.String(255), nullable=True),
        sa.Column("catatan", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(op.f("ix_model_versi_aktif"), "model_versi", ["aktif"])

    op.create_table(
        "prediksi",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("produk_id", sa.Integer(), nullable=False),
        sa.Column("tanggal", sa.Date(), nullable=False),
        sa.Column("nilai", sa.Double(), nullable=False),
        sa.Column(
            "metode",
            sa.Enum("model", "seasonal_naive", "rata_rata_7", name="metodeprediksi"),
            nullable=False,
        ),
        sa.Column("simpangan_galat", sa.Double(), nullable=False),
        sa.Column("model_versi_id", sa.Integer(), nullable=True),
        sa.Column("dibuat_pada", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        # Satu prediksi per produk per tanggal; unique ini juga melayani
        # foreign key produk_id.
        sa.UniqueConstraint("produk_id", "tanggal", name=op.f("uq_prediksi_produk_id_tanggal")),
        sa.ForeignKeyConstraint(
            ["produk_id"], ["produk.id"], name=op.f("fk_prediksi_produk_id"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["model_versi_id"],
            ["model_versi.id"],
            name=op.f("fk_prediksi_model_versi_id"),
            ondelete="SET NULL",
        ),
    )
    op.create_index(op.f("ix_prediksi_tanggal"), "prediksi", ["tanggal"])
    op.create_index(op.f("ix_prediksi_model_versi_id"), "prediksi", ["model_versi_id"])


def downgrade() -> None:
    op.drop_table("prediksi")
    op.drop_table("model_versi")
