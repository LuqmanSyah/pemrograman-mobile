"""transaksi dan stok

Tabel transaksi, transaksi_item, pembayaran_midtrans, dan pergerakan_stok
(PRD bagian 11).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _waktu_dibuat_diubah() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    ]


def upgrade() -> None:
    op.create_table(
        "transaksi",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nomor", sa.String(30), nullable=False),
        sa.Column("kasir_id", sa.Integer(), nullable=False),
        sa.Column("waktu", sa.DateTime(), nullable=False),
        sa.Column("total", sa.Integer(), nullable=False),
        sa.Column("metode", sa.Enum("tunai", "non_tunai", name="metodebayar"), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "menunggu_pembayaran", "lunas", "gagal", "dibatalkan", name="statustransaksi"
            ),
            nullable=False,
        ),
        sa.Column("uang_diterima", sa.Integer(), nullable=True),
        sa.Column(
            "sumber",
            sa.Enum("aplikasi", "impor", name="sumbertransaksi"),
            nullable=False,
            server_default="aplikasi",
        ),
        sa.Column("kunci_idempoten", sa.String(64), nullable=True),
        sa.Column("alasan_batal", sa.String(255), nullable=True),
        sa.Column("dibatalkan_oleh", sa.String(100), nullable=True),
        sa.Column("dibatalkan_pada", sa.DateTime(), nullable=True),
        *_waktu_dibuat_diubah(),
        sa.UniqueConstraint("nomor", name=op.f("uq_transaksi_nomor")),
        sa.UniqueConstraint("kunci_idempoten", name=op.f("uq_transaksi_kunci_idempoten")),
        sa.ForeignKeyConstraint(
            ["kasir_id"], ["users.id"], name=op.f("fk_transaksi_kasir_id"), ondelete="RESTRICT"
        ),
        sa.CheckConstraint("total > 0", name=op.f("ck_transaksi_total_positif")),
    )
    # ix_transaksi_kasir_waktu juga melayani foreign key kasir_id.
    op.create_index("ix_transaksi_kasir_waktu", "transaksi", ["kasir_id", "waktu"])
    op.create_index("ix_transaksi_status_waktu", "transaksi", ["status", "waktu"])
    op.create_index(op.f("ix_transaksi_waktu"), "transaksi", ["waktu"])

    op.create_table(
        "transaksi_item",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("transaksi_id", sa.Integer(), nullable=False),
        sa.Column("produk_id", sa.Integer(), nullable=False),
        sa.Column("jumlah", sa.Integer(), nullable=False),
        sa.Column("harga", sa.Integer(), nullable=False),
        sa.Column("subtotal", sa.Integer(), nullable=False),
        # Unique ini juga melayani foreign key transaksi_id.
        sa.UniqueConstraint(
            "transaksi_id", "produk_id", name=op.f("uq_transaksi_item_transaksi_id_produk_id")
        ),
        sa.ForeignKeyConstraint(
            ["transaksi_id"],
            ["transaksi.id"],
            name=op.f("fk_transaksi_item_transaksi_id"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["produk_id"],
            ["produk.id"],
            name=op.f("fk_transaksi_item_produk_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("jumlah > 0", name=op.f("ck_transaksi_item_jumlah_positif")),
    )
    op.create_index(op.f("ix_transaksi_item_produk_id"), "transaksi_item", ["produk_id"])

    op.create_table(
        "pembayaran_midtrans",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("transaksi_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.String(50), nullable=False),
        sa.Column("snap_token", sa.String(255), nullable=False),
        sa.Column("redirect_url", sa.String(255), nullable=False),
        sa.Column("kedaluwarsa_pada", sa.DateTime(), nullable=False),
        sa.Column("midtrans_transaction_id", sa.String(64), nullable=True),
        sa.Column("jenis_pembayaran", sa.String(30), nullable=True),
        sa.Column("status_midtrans", sa.String(20), nullable=True),
        sa.Column("waktu_lunas", sa.DateTime(), nullable=True),
        sa.Column("notifikasi_terakhir", sa.JSON(), nullable=True),
        *_waktu_dibuat_diubah(),
        sa.UniqueConstraint("transaksi_id", name=op.f("uq_pembayaran_midtrans_transaksi_id")),
        sa.UniqueConstraint("order_id", name=op.f("uq_pembayaran_midtrans_order_id")),
        sa.ForeignKeyConstraint(
            ["transaksi_id"],
            ["transaksi.id"],
            name=op.f("fk_pembayaran_midtrans_transaksi_id"),
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "pergerakan_stok",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("produk_id", sa.Integer(), nullable=False),
        sa.Column("waktu", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column(
            "jenis",
            sa.Enum(
                "produksi", "penjualan", "pengembalian", "penyesuaian", name="jenispergerakan"
            ),
            nullable=False,
        ),
        sa.Column(
            "jenis_penyesuaian",
            sa.Enum("sisa", "rusak", "koreksi", name="jenispenyesuaian"),
            nullable=True,
        ),
        sa.Column("jumlah", sa.Integer(), nullable=False),
        sa.Column("saldo", sa.Integer(), nullable=False),
        sa.Column("transaksi_id", sa.Integer(), nullable=True),
        sa.Column("dicatat_oleh", sa.String(100), nullable=True),
        sa.Column("keterangan", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(
            ["produk_id"],
            ["produk.id"],
            name=op.f("fk_pergerakan_stok_produk_id"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["transaksi_id"],
            ["transaksi.id"],
            name=op.f("fk_pergerakan_stok_transaksi_id"),
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint("jumlah <> 0", name=op.f("ck_pergerakan_stok_jumlah_bukan_nol")),
        sa.CheckConstraint("saldo >= 0", name=op.f("ck_pergerakan_stok_saldo_tidak_negatif")),
        sa.CheckConstraint(
            "(jenis = 'penyesuaian') = (jenis_penyesuaian IS NOT NULL)",
            name=op.f("ck_pergerakan_stok_jenis_penyesuaian_sesuai"),
        ),
    )
    # Kartu stok dibaca per produk, urut waktu; indeks ini juga melayani
    # foreign key produk_id.
    op.create_index(
        "ix_pergerakan_stok_produk_waktu", "pergerakan_stok", ["produk_id", "waktu"]
    )
    op.create_index(
        op.f("ix_pergerakan_stok_transaksi_id"), "pergerakan_stok", ["transaksi_id"]
    )


def downgrade() -> None:
    # Urutan kebalikan dari upgrade: tabel yang merujuk transaksi dihapus dulu.
    # Indeks dan foreign key ikut terhapus bersama tabelnya.
    op.drop_table("pergerakan_stok")
    op.drop_table("pembayaran_midtrans")
    op.drop_table("transaksi_item")
    op.drop_table("transaksi")
