"""Laporan keuangan. Semua angka dihitung oleh MySQL, bukan perulangan Python."""

from datetime import date, timedelta

from sqlalchemy import and_, case, func, select
from sqlalchemy.orm import Session

from ..models import Kegiatan, Tipe, User
from ..schemas import KategoriTotal, LaporanHarian, RingkasanHari
from .galat import InputTidakValid

MAKS_HARI_RENTANG = 31

_ANGKA = (
    "jumlah_kegiatan",
    "selesai",
    "pemasukan",
    "pengeluaran",
    "tabungan",
    "pemasukan_selesai",
    "pengeluaran_selesai",
)


def _kolom_ringkasan():
    """Kolom agregat yang dipakai bersama oleh laporan harian dan rentang.

    Semua angka dihitung oleh MySQL (COUNT, SUM(CASE WHEN ...), COALESCE),
    bukan dengan perulangan Python atas setiap baris kegiatan. COALESCE
    mengubah NULL (SUM atas nol baris) menjadi 0.
    """
    selesai = Kegiatan.selesai.is_(True)
    masuk = Kegiatan.tipe == Tipe.pemasukan
    keluar = Kegiatan.tipe == Tipe.pengeluaran

    def jumlah(kondisi, nilai=Kegiatan.nominal):
        return func.coalesce(func.sum(case((kondisi, nilai), else_=0)), 0)

    return (
        func.count(Kegiatan.id).label("jumlah_kegiatan"),
        jumlah(selesai, 1).label("selesai"),
        jumlah(masuk).label("pemasukan"),
        jumlah(keluar).label("pengeluaran"),
        # Tabungan = pemasukan - pengeluaran, juga dihitung di SQL.
        func.coalesce(
            func.sum(
                case(
                    (masuk, Kegiatan.nominal),
                    (keluar, -Kegiatan.nominal),
                    else_=0,
                )
            ),
            0,
        ).label("tabungan"),
        jumlah(and_(masuk, selesai)).label("pemasukan_selesai"),
        jumlah(and_(keluar, selesai)).label("pengeluaran_selesai"),
    )


def _angka(row) -> dict[str, int]:
    """MySQL membalas SUM sebagai DECIMAL; ubah menjadi int untuk JSON."""
    return {k: int(row._mapping[k]) for k in _ANGKA}


def harian(db: Session, user: User, tanggal: date) -> LaporanHarian:
    """Ringkasan satu hari dan pengeluaran per kategori (terbesar dulu)."""
    ringkasan = db.execute(
        select(*_kolom_ringkasan()).where(
            Kegiatan.user_id == user.id, Kegiatan.tanggal == tanggal
        )
    ).one()

    total = func.sum(Kegiatan.nominal).label("total")
    per_kategori = db.execute(
        select(Kegiatan.kategori, total)
        .where(
            Kegiatan.user_id == user.id,
            Kegiatan.tanggal == tanggal,
            Kegiatan.tipe == Tipe.pengeluaran,
        )
        .group_by(Kegiatan.kategori)
        .order_by(total.desc(), Kegiatan.kategori)
    ).all()

    return LaporanHarian(
        tanggal=tanggal,
        **_angka(ringkasan),
        per_kategori=[KategoriTotal(kategori=k, total=int(t)) for k, t in per_kategori],
    )


def rentang(db: Session, user: User, mulai: date, sampai: date) -> list[RingkasanHari]:
    """Ringkasan setiap hari dari `mulai` sampai `sampai` (urut naik), termasuk
    hari tanpa kegiatan (semua angka 0). Maksimal 31 hari."""
    if sampai < mulai:
        raise InputTidakValid("Tanggal sampai tidak boleh sebelum tanggal mulai")
    jumlah_hari = (sampai - mulai).days + 1
    if jumlah_hari > MAKS_HARI_RENTANG:
        raise InputTidakValid(
            f"Rentang maksimal {MAKS_HARI_RENTANG} hari (diminta {jumlah_hari} hari)"
        )

    # Satu query untuk seluruh rentang: satu baris per tanggal yang punya kegiatan.
    rows = db.execute(
        select(Kegiatan.tanggal, *_kolom_ringkasan())
        .where(Kegiatan.user_id == user.id, Kegiatan.tanggal.between(mulai, sampai))
        .group_by(Kegiatan.tanggal)
    ).all()
    per_tanggal = {row.tanggal: _angka(row) for row in rows}

    # Melengkapi hari kosong (maksimal 31 iterasi, bukan perulangan atas data).
    nol = dict.fromkeys(_ANGKA, 0)
    hasil = []
    for i in range(jumlah_hari):
        hari = mulai + timedelta(days=i)
        hasil.append(RingkasanHari(tanggal=hari, **per_tanggal.get(hari, nol)))
    return hasil
