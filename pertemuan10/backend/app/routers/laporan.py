from datetime import date

from fastapi import APIRouter, Query

from ..deps import DbSession, UserAktif
from ..layanan import laporan as layanan
from ..schemas import LaporanHarian, RingkasanHari

router = APIRouter(prefix="/laporan", tags=["laporan"])

# Query agregat ada di app/layanan/laporan.py (dipakai juga oleh GraphQL).
# `InputTidakValid` dari layanan diubah menjadi 400 oleh handler di main.py.


@router.get("/harian", response_model=LaporanHarian)
def laporan_harian(
    db: DbSession,
    user: UserAktif,
    tanggal: date = Query(description="Format YYYY-MM-DD", examples=["2026-10-06"]),
):
    """Ringkasan satu hari dan pengeluaran per kategori (terbesar dulu).

    `pemasukan`/`pengeluaran`/`tabungan` adalah rencana (semua kegiatan), sama
    seperti aturan bisnis pertemuan 7. `*_selesai` adalah realisasi.
    """
    return layanan.harian(db, user, tanggal)


@router.get(
    "/rentang",
    response_model=list[RingkasanHari],
    responses={400: {"description": "Rentang terbalik atau lebih dari 31 hari"}},
)
def laporan_rentang(
    db: DbSession,
    user: UserAktif,
    mulai: date = Query(description="Tanggal awal (inklusif)", examples=["2026-10-01"]),
    sampai: date = Query(description="Tanggal akhir (inklusif)", examples=["2026-10-07"]),
):
    """Ringkasan setiap hari dari `mulai` sampai `sampai` (urut naik), termasuk
    hari tanpa kegiatan (semua angka 0). Maksimal 31 hari."""
    return layanan.rentang(db, user, mulai, sampai)
