"""Profil jam penjualan (PRD 5.9).

Untuk setiap hari dalam seminggu dan setiap jam: berapa bagian dari unit
terjual sehari yang biasanya terjadi pada jam itu. Dari profil ini dihitung
`sisa_proporsi`, yaitu bagian penjualan hari itu yang biasanya masih akan
terjadi setelah waktu tertentu.

Jam buka dan tutup toko tidak disimpan di mana pun: profil sudah memuatnya.
Pada data Toko Roti Senja penjualan terjadi pukul 07.00-20.00 dengan jeda
siang sekitar 13.30-16.00; jam tanpa penjualan bernilai 0, sehingga sebelum
toko buka sisa proporsinya 1 dan setelah tutup 0. Bila jam buka berubah,
profil ikut berubah dalam beberapa minggu tanpa pengaturan tambahan.

Profil memakai 8 minggu terakhir yang punya data latih (saringan yang sama
dengan pelatihan), agar pola musiman terbaru yang dipakai.
"""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import extract, func, select
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Transaksi, TransaksiItem
from . import data_latih

JENDELA_HARI = 56  # 8 minggu
# Hari dianggap selesai (toko sudah tutup) bila sisa penjualan yang biasanya
# masih terjadi kurang dari 1% unit harian.
AMBANG_SELESAI = 0.01


@dataclass(frozen=True)
class ProfilJam:
    """porsi[hari][jam]: hari 0 = Senin ... 6 = Minggu, jam 0..23; setiap
    baris berjumlah 1 (atau semuanya 0 bila tidak ada data sama sekali)."""

    porsi: tuple[tuple[float, ...], ...]
    data_mulai: date | None = None
    data_sampai: date | None = None

    def sisa_proporsi(self, waktu: datetime) -> float:
        """Bagian penjualan hari itu yang biasanya terjadi setelah `waktu`.
        Jam yang sedang berjalan dihitung sebanding dengan menit yang tersisa."""
        baris = self.porsi[waktu.weekday()]
        if not any(baris):
            return 1.0  # tanpa data profil: anggap seluruh hari masih tersisa
        sisa_jam = 1 - (waktu.minute * 60 + waktu.second) / 3600
        return min(1.0, sum(baris[waktu.hour + 1 :]) + baris[waktu.hour] * sisa_jam)

    def hari_selesai(self, waktu: datetime) -> bool:
        return self.sisa_proporsi(waktu) < AMBANG_SELESAI


def hitung(db: Session | Connection, sebelum: date) -> ProfilJam:
    """Profil dari 56 hari terakhir yang punya data, sebelum tanggal `sebelum`.

    Hari dalam seminggu tanpa data (misalnya hari tutup) memakai profil
    gabungan semua hari."""
    syarat = [*data_latih.kondisi(settings.data_latih_aplikasi_mulai)]
    batas = datetime.combine(sebelum, time())
    akhir = db.execute(
        select(func.max(Transaksi.waktu)).where(*syarat, Transaksi.waktu < batas)
    ).scalar_one()
    if akhir is None:
        return ProfilJam(tuple((0.0,) * 24 for _ in range(7)))
    akhir_tgl = akhir.date() if isinstance(akhir, datetime) else date.fromisoformat(str(akhir)[:10])
    mulai = akhir_tgl - timedelta(days=JENDELA_HARI - 1)

    tgl = func.date(Transaksi.waktu)
    jam = extract("hour", Transaksi.waktu)
    q = (
        select(tgl, jam, func.sum(TransaksiItem.jumlah))
        .join(TransaksiItem, TransaksiItem.transaksi_id == Transaksi.id)
        .where(*syarat, Transaksi.waktu >= datetime.combine(mulai, time()), Transaksi.waktu < batas)
        .group_by(tgl, jam)
    )
    unit = [[0.0] * 24 for _ in range(7)]
    for t, j, n in db.execute(q).all():
        hari = (t if isinstance(t, date) else date.fromisoformat(str(t))).weekday()
        unit[hari][int(j)] += float(n)
    return ProfilJam(_normalkan(unit), mulai, akhir_tgl)


def _normalkan(unit: list[list[float]]) -> tuple[tuple[float, ...], ...]:
    gabungan = [sum(unit[h][j] for h in range(7)) for j in range(24)]
    total_gabungan = sum(gabungan)
    hasil = []
    for baris in unit:
        total = sum(baris)
        if total > 0:
            hasil.append(tuple(n / total for n in baris))
        elif total_gabungan > 0:
            hasil.append(tuple(n / total_gabungan for n in gabungan))
        else:
            hasil.append((0.0,) * 24)
    return tuple(hasil)


def batas_hari_lengkap(profil: ProfilJam, sekarang: datetime) -> date:
    """Tanggal pertama yang belum selesai: hari ini, atau besok bila toko
    sudah tutup. Data latih hanya memakai tanggal sebelum batas ini, dan
    prediksi dimulai dari tanggal ini (DESAIN-TEKNIS 6.4)."""
    hari_ini = sekarang.date()
    return hari_ini + timedelta(days=1) if profil.hari_selesai(sekarang) else hari_ini
