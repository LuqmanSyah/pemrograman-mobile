"""nomor versi model

Kolom model_versi.nomor untuk label versi berurutan ("v2" setelah "v1").
Sebelumnya label memakai id, padahal auto-increment MySQL berlompat: INSERT
yang ditolak indeks unik sedang_diproses (409) atau dibatalkan tetap memakan
nilai id. Baris yang sudah ada diberi nomor menurut urutan id.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | Sequence[str] | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("model_versi", sa.Column("nomor", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE model_versi m JOIN ("
        " SELECT id, ROW_NUMBER() OVER (ORDER BY id) AS n FROM model_versi"
        ") urut ON urut.id = m.id SET m.nomor = urut.n"
    )
    op.alter_column("model_versi", "nomor", existing_type=sa.Integer(), nullable=False)
    op.create_unique_constraint(op.f("uq_model_versi_nomor"), "model_versi", ["nomor"])


def downgrade() -> None:
    op.drop_constraint(op.f("uq_model_versi_nomor"), "model_versi", type_="unique")
    op.drop_column("model_versi", "nomor")
