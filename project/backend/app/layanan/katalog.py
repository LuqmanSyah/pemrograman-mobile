"""Katalog dan stok untuk aplikasi (US-06, US-19)."""

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from ..models import Kategori, Produk


def daftar_kategori(db: Session) -> list[Kategori]:
    """Kategori aktif, terurut `urutan` lalu nama (filter katalog)."""
    return list(
        db.scalars(
            select(Kategori).where(Kategori.aktif.is_(True)).order_by(Kategori.urutan, Kategori.nama)
        ).all()
    )


def _pola_cari(q: str) -> str:
    """Pola LIKE "mengandung q"; % dan _ dari pengguna dibaca apa adanya."""
    aman = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{aman}%"


def daftar_produk(
    db: Session,
    q: str | None = None,
    kategori_id: int | None = None,
    *,
    urut_stok: bool = False,
) -> list[Produk]:
    """Produk aktif dari kategori aktif (US-05 KP 2, US-06).

    Pencarian tidak membedakan huruf besar-kecil: kolatasi bawaan MySQL
    (utf8mb4_0900_ai_ci) sudah *case-insensitive*, dan `ilike` menjamin hal
    yang sama di SQLite saat pengujian.
    """
    stmt = (
        select(Produk)
        .join(Produk.kategori)
        .options(contains_eager(Produk.kategori))
        .where(Produk.aktif.is_(True), Kategori.aktif.is_(True))
    )
    if q and q.strip():
        stmt = stmt.where(Produk.nama.ilike(_pola_cari(q), escape="\\"))
    if kategori_id is not None:
        stmt = stmt.where(Produk.kategori_id == kategori_id)
    if urut_stok:
        # US-19 KP 1: stok terkecil lebih dulu.
        stmt = stmt.order_by(Produk.stok, Produk.nama)
    else:
        stmt = stmt.order_by(Produk.nama)
    return list(db.scalars(stmt).all())
