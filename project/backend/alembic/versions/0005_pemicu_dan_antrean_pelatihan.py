"""pemicu dan antrean pelatihan

Kolom pemicu dan dipicu_oleh untuk riwayat pelatihan di halaman Model
(wireframe W17), dan kolom terhitung sedang_diproses dengan indeks unik
agar paling banyak satu pelatihan antre atau berjalan (US-24, 409 di
POST /internal/model/latih).

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | Sequence[str] | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "model_versi",
        sa.Column(
            "pemicu",
            sa.Enum("terjadwal", "manual", name="pemicupelatihan"),
            nullable=False,
            server_default="manual",
        ),
    )
    op.add_column("model_versi", sa.Column("dipicu_oleh", sa.String(100), nullable=True))
    op.add_column(
        "model_versi",
        sa.Column(
            "sedang_diproses",
            sa.Integer(),
            sa.Computed("CASE WHEN status IN ('antre', 'berjalan') THEN 1 END", persisted=True),
            nullable=True,
        ),
    )
    op.create_unique_constraint(
        op.f("uq_model_versi_sedang_diproses"), "model_versi", ["sedang_diproses"]
    )


def downgrade() -> None:
    op.drop_constraint(op.f("uq_model_versi_sedang_diproses"), "model_versi", type_="unique")
    op.drop_column("model_versi", "sedang_diproses")
    op.drop_column("model_versi", "dipicu_oleh")
    op.drop_column("model_versi", "pemicu")
