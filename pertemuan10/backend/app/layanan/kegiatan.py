"""Operasi kegiatan milik satu pengguna. Semua query difilter `user_id`."""

from datetime import date

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from ..models import Kegiatan, Tipe, User
from ..schemas import KegiatanInput, KegiatanOut, Urutan
from .galat import TidakDitemukan


def ambil_milik(db: Session, kegiatan_id: int, user: User) -> Kegiatan:
    """Kegiatan milik user lain dianggap tidak ada (404, bukan 403),
    agar orang lain tidak bisa menebak id mana yang ada."""
    k = db.get(Kegiatan, kegiatan_id)
    if k is None or k.user_id != user.id:
        raise TidakDitemukan("Kegiatan tidak ditemukan")
    return k


def query_daftar(
    user: User,
    tanggal: date | None = None,
    tipe: Tipe | None = None,
    selesai: bool | None = None,
    q: str | None = None,
) -> Select:
    """Query kegiatan yang cocok dengan filter, belum diurutkan dan belum dipotong."""
    stmt = select(Kegiatan).where(Kegiatan.user_id == user.id)
    if tanggal:
        stmt = stmt.where(Kegiatan.tanggal == tanggal)
    if tipe:
        stmt = stmt.where(Kegiatan.tipe == tipe)
    # `is not None`, bukan `if selesai:`, agar selesai=false tetap memfilter.
    if selesai is not None:
        stmt = stmt.where(Kegiatan.selesai == selesai)
    if q:
        stmt = stmt.where(Kegiatan.judul.contains(q))
    return stmt


def hitung(db: Session, stmt: Select) -> int:
    """Jumlah seluruh baris hasil [query_daftar] (sebelum limit/offset)."""
    return db.scalar(select(func.count()).select_from(stmt.subquery()))


def ambil_halaman(
    db: Session, stmt: Select, urut: Urutan, limit: int, offset: int
) -> list[Kegiatan]:
    """Kegiatan yang belum selesai tetap ditampilkan lebih dulu."""
    if urut == Urutan.terbaru:
        urutan = (Kegiatan.tanggal.desc(), Kegiatan.id.desc())
    else:
        urutan = (Kegiatan.tanggal.asc(), Kegiatan.id.asc())
    stmt = stmt.order_by(Kegiatan.selesai, *urutan).limit(limit).offset(offset)
    return list(db.scalars(stmt).all())


def tambah(db: Session, user: User, data: KegiatanInput) -> Kegiatan:
    # user_id diambil dari token, bukan dari badan request.
    k = Kegiatan(**data.model_dump(), user_id=user.id)
    db.add(k)
    db.commit()
    db.refresh(k)  # baca ulang: id dan created_at diisi oleh database
    return k


def ganti(db: Session, k: Kegiatan, data: KegiatanInput) -> Kegiatan:
    """Mengganti seluruh field kegiatan."""
    for kolom, nilai in data.model_dump().items():
        setattr(k, kolom, nilai)
    db.commit()
    db.refresh(k)
    return k


def ubah_sebagian(db: Session, k: Kegiatan, perubahan: dict) -> Kegiatan:
    """Hanya field di [perubahan] yang diganti, lalu aturan bisnis dicek ulang.

    Melempar `pydantic.ValidationError` bila gabungannya tidak valid.
    """
    gabungan = KegiatanOut.model_validate(k).model_dump()
    gabungan.update(perubahan)
    # Validasi ulang agar aturan bisnis tetap berlaku setelah digabung.
    return ganti(db, k, KegiatanInput.model_validate(gabungan))


def hapus(db: Session, k: Kegiatan) -> None:
    db.delete(k)
    db.commit()
