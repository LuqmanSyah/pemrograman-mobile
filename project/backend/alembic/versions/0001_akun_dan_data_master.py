"""akun dan data master

Tabel users, kategori, produk, dan pengaturan (PRD bagian 11).

Revision ID: 0001
Revises:
Create Date: 2026-12-13
"""

from collections.abc import Sequence
from datetime import time

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _waktu_dibuat_diubah() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nama", sa.String(100), nullable=False),
        sa.Column("email", sa.String(150), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("peran", sa.Enum("kasir", "pemilik", name="peran"), nullable=False),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_waktu_dibuat_diubah(),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )

    op.create_table(
        "kategori",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nama", sa.String(50), nullable=False),
        sa.Column("urutan", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_waktu_dibuat_diubah(),
        sa.UniqueConstraint("nama", name=op.f("uq_kategori_nama")),
    )

    op.create_table(
        "produk",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nama", sa.String(100), nullable=False),
        sa.Column("kategori_id", sa.Integer(), nullable=False),
        sa.Column("harga", sa.Integer(), nullable=False),
        sa.Column("umur_simpan_hari", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("foto", sa.String(255), nullable=True),
        sa.Column("stok", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_waktu_dibuat_diubah(),
        sa.UniqueConstraint("nama", name=op.f("uq_produk_nama")),
        sa.ForeignKeyConstraint(
            ["kategori_id"],
            ["kategori.id"],
            name=op.f("fk_produk_kategori_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("harga > 0", name=op.f("ck_produk_harga_positif")),
        sa.CheckConstraint("umur_simpan_hari >= 1", name=op.f("ck_produk_umur_simpan_minimal")),
        sa.CheckConstraint("stok >= 0", name=op.f("ck_produk_stok_tidak_negatif")),
    )
    op.create_index(op.f("ix_produk_kategori_id"), "produk", ["kategori_id"])

    pengaturan = op.create_table(
        "pengaturan",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column(
            "faktor_pengaman", sa.Numeric(3, 2), nullable=False, server_default="0.50"
        ),
        sa.Column("jam_pelatihan", sa.Time(), nullable=False, server_default="23:00:00"),
        sa.Column("hari_tutup", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("id = 1", name=op.f("ck_pengaturan_satu_baris")),
        sa.CheckConstraint(
            "faktor_pengaman BETWEEN 0 AND 2",
            name=op.f("ck_pengaturan_faktor_pengaman_rentang"),
        ),
    )
    # Satu-satunya baris pengaturan, berisi nilai bawaan US-25. Hari tutup
    # mingguan diisi setelah eksplorasi data (M2).
    op.bulk_insert(
        pengaturan,
        [{"id": 1, "faktor_pengaman": 0.5, "jam_pelatihan": time(23, 0), "hari_tutup": []}],
    )


def downgrade() -> None:
    op.drop_table("pengaturan")
    # Indeks ikut terhapus bersama tabel produk (beserta foreign key-nya).
    op.drop_table("produk")
    op.drop_table("kategori")
    op.drop_table("users")
