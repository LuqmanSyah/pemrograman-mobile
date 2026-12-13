"""login terakhir dan peran sistem

Kolom users.login_terakhir dan peran "sistem" untuk akun Data Historis,
keduanya dibutuhkan halaman Pengguna aplikasi di panel (wireframe W06).

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-13
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | Sequence[str] | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERAN_LAMA = sa.Enum("kasir", "pemilik", name="peran")
PERAN_BARU = sa.Enum("kasir", "pemilik", "sistem", name="peran")


def upgrade() -> None:
    op.add_column("users", sa.Column("login_terakhir", sa.DateTime(), nullable=True))
    op.alter_column(
        "users", "peran", existing_type=PERAN_LAMA, type_=PERAN_BARU, existing_nullable=False
    )


def downgrade() -> None:
    # Akun sistem tidak punya padanan di enum lama; jadikan kasir nonaktif
    # (sama dengan aturan impor sebelum revisi ini).
    op.execute("UPDATE users SET peran = 'kasir', aktif = 0 WHERE peran = 'sistem'")
    op.alter_column(
        "users", "peran", existing_type=PERAN_BARU, type_=PERAN_LAMA, existing_nullable=False
    )
    op.drop_column("users", "login_terakhir")
