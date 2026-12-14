"""Ringkasan penjualan untuk dashboard dan laporan (US-26, US-27, US-28).

Hanya transaksi `lunas` yang dihitung (US-27 KP 5). Berbeda dengan data
latih, transaksi uji tidak disaring: dashboard dan laporan menampilkan isi
basis data apa adanya, sama dengan daftar transaksi.

Dashboard aplikasi dan panel sama-sama memakai fungsi di modul ini (lewat
GraphQL), sehingga angkanya sama untuk tanggal yang sama (UAT-14).

Pengelompokan per minggu dan bulan dilakukan di Python dari total harian,
supaya kueri yang sama berjalan di MySQL dan SQLite (tes).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from enum import Enum

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, selectinload

from ..models import (
    JenisPenyesuaian,
    JenisPergerakan,
    MetodeBayar,
    PergerakanStok,
    Produk,
    StatusTransaksi,
    Transaksi,
    TransaksiItem,
)

MAKS_HARI_LAPORAN = 366
_LUNAS = Transaksi.status == StatusTransaksi.lunas


class Kelompok(str, Enum):
    hari = "hari"
    minggu = "minggu"
    bulan = "bulan"


class RentangTidakValid(ValueError):
    pass


def _awal(t: date) -> datetime:
    return datetime.combine(t, time())


def _rentang(mulai: date, sampai: date):
    """Syarat waktu transaksi untuk mulai..sampai (inklusif), ramah indeks."""
    return Transaksi.waktu >= _awal(mulai), Transaksi.waktu < _awal(sampai + timedelta(days=1))


def _tgl(nilai) -> date:
    return nilai if isinstance(nilai, date) else date.fromisoformat(str(nilai)[:10])


def cek_rentang(mulai: date, sampai: date, maks: int = MAKS_HARI_LAPORAN) -> None:
    if sampai < mulai:
        raise RentangTidakValid("Tanggal akhir tidak boleh sebelum tanggal awal")
    if (sampai - mulai).days + 1 > maks:
        raise RentangTidakValid(f"Rentang laporan paling panjang {maks} hari")


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RingkasanHari:
    tanggal: date
    omzet: int
    jumlah_transaksi: int
    jumlah_non_tunai: int

    @property
    def rata_rata_transaksi(self) -> int:
        return round(self.omzet / self.jumlah_transaksi) if self.jumlah_transaksi else 0


def ringkasan_hari(db: Session, tanggal: date) -> RingkasanHari:
    omzet, jumlah, non_tunai = db.execute(
        select(
            func.coalesce(func.sum(Transaksi.total), 0),
            func.count(Transaksi.id),
            func.coalesce(func.sum(case((Transaksi.metode == MetodeBayar.non_tunai, 1), else_=0)), 0),
        ).where(_LUNAS, *_rentang(tanggal, tanggal))
    ).one()
    return RingkasanHari(tanggal, int(omzet), int(jumlah), int(non_tunai))


@dataclass(frozen=True)
class TitikOmzet:
    tanggal: date
    omzet: int
    jumlah_transaksi: int


def omzet_harian(db: Session, sampai: date, hari: int) -> list[TitikOmzet]:
    """Omzet setiap tanggal dari `sampai - hari + 1` sampai `sampai`. Tanggal
    tanpa transaksi bernilai 0 (toko tutup atau belum ada penjualan)."""
    mulai = sampai - timedelta(days=hari - 1)
    tgl = func.date(Transaksi.waktu)
    baris = {
        _tgl(t): (int(o), int(n))
        for t, o, n in db.execute(
            select(tgl, func.sum(Transaksi.total), func.count(Transaksi.id))
            .where(_LUNAS, *_rentang(mulai, sampai))
            .group_by(tgl)
        ).all()
    }
    return [
        TitikOmzet(t, *baris.get(t, (0, 0)))
        for t in (mulai + timedelta(days=i) for i in range(hari))
    ]


@dataclass(frozen=True)
class ProdukTerjual:
    produk: Produk
    unit: int
    omzet: int


def penjualan_per_produk(db: Session, mulai: date, sampai: date, batas: int | None = None) -> list[ProdukTerjual]:
    """Unit dan omzet per produk, omzet terbesar lebih dulu (dashboard:
    unit terbanyak; lihat `produk_terlaris`)."""
    unit = func.sum(TransaksiItem.jumlah)
    omzet = func.sum(TransaksiItem.subtotal)
    q = (
        select(TransaksiItem.produk_id, unit, omzet)
        .join(Transaksi, Transaksi.id == TransaksiItem.transaksi_id)
        .where(_LUNAS, *_rentang(mulai, sampai))
        .group_by(TransaksiItem.produk_id)
        .order_by(omzet.desc(), unit.desc(), TransaksiItem.produk_id)
    )
    if batas:
        q = q.limit(batas)
    return _dengan_produk(db, [(pid, int(u), int(o)) for pid, u, o in db.execute(q).all()])


def produk_terlaris(db: Session, tanggal: date, batas: int = 5) -> list[ProdukTerjual]:
    """Produk dengan unit terjual terbanyak pada `tanggal` (US-26 KP 3)."""
    unit = func.sum(TransaksiItem.jumlah)
    q = (
        select(TransaksiItem.produk_id, unit, func.sum(TransaksiItem.subtotal))
        .join(Transaksi, Transaksi.id == TransaksiItem.transaksi_id)
        .where(_LUNAS, *_rentang(tanggal, tanggal))
        .group_by(TransaksiItem.produk_id)
        .order_by(unit.desc(), TransaksiItem.produk_id)
        .limit(batas)
    )
    return _dengan_produk(db, [(pid, int(u), int(o)) for pid, u, o in db.execute(q).all()])


def _dengan_produk(db: Session, baris: list[tuple[int, int, int]]) -> list[ProdukTerjual]:
    produk = _ambil_produk(db, [b[0] for b in baris])
    return [ProdukTerjual(produk[pid], u, o) for pid, u, o in baris]


def _ambil_produk(db: Session, ids) -> dict[int, Produk]:
    ids = list(set(ids))
    if not ids:
        return {}
    return {
        p.id: p
        for p in db.scalars(
            select(Produk).options(selectinload(Produk.kategori)).where(Produk.id.in_(ids))
        ).all()
    }


@dataclass(frozen=True)
class PorsiMetode:
    metode: MetodeBayar
    jumlah_transaksi: int
    omzet: int


def porsi_metode(db: Session, tanggal: date) -> list[PorsiMetode]:
    """Tunai dan non-tunai (Midtrans) pada `tanggal` (US-26 KP 4). Kedua
    metode selalu ada, walau nol."""
    baris = {
        m: (int(n), int(o))
        for m, n, o in db.execute(
            select(Transaksi.metode, func.count(Transaksi.id), func.sum(Transaksi.total))
            .where(_LUNAS, *_rentang(tanggal, tanggal))
            .group_by(Transaksi.metode)
        ).all()
    }
    return [PorsiMetode(m, *baris.get(m, (0, 0))) for m in MetodeBayar]


def transaksi_terakhir(db: Session, tanggal: date) -> datetime | None:
    """Waktu transaksi lunas terakhir pada `tanggal` ("sampai 09.41")."""
    return db.execute(
        select(func.max(Transaksi.waktu)).where(_LUNAS, *_rentang(tanggal, tanggal))
    ).scalar_one()


# ---------------------------------------------------------------------------
# Laporan (US-27)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Periode:
    mulai: date
    sampai: date
    omzet: int = 0
    unit: int = 0
    jumlah_transaksi: int = 0
    hari_buka: int = 0


def _kunci_periode(t: date, kelompok: Kelompok, mulai: date, sampai: date) -> tuple[date, date]:
    if kelompok is Kelompok.hari:
        return t, t
    if kelompok is Kelompok.minggu:
        awal = t - timedelta(days=t.weekday())
        akhir = awal + timedelta(days=6)
    else:
        awal = t.replace(day=1)
        akhir = (awal + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    # Periode di tepi rentang dipotong sesuai filter.
    return max(awal, mulai), min(akhir, sampai)


def _semua_periode(mulai: date, sampai: date, kelompok: Kelompok) -> list[tuple[date, date]]:
    hasil, t = [], mulai
    while t <= sampai:
        p = _kunci_periode(t, kelompok, mulai, sampai)
        hasil.append(p)
        t = p[1] + timedelta(days=1)
    return hasil


def _harian(db: Session, mulai: date, sampai: date) -> dict[date, tuple[int, int]]:
    """tanggal -> (omzet, jumlah transaksi)."""
    tgl = func.date(Transaksi.waktu)
    return {
        _tgl(t): (int(o), int(n))
        for t, o, n in db.execute(
            select(tgl, func.sum(Transaksi.total), func.count(Transaksi.id))
            .where(_LUNAS, *_rentang(mulai, sampai))
            .group_by(tgl)
        ).all()
    }


def _unit_harian(db: Session, mulai: date, sampai: date) -> dict[date, int]:
    tgl = func.date(Transaksi.waktu)
    return {
        _tgl(t): int(u)
        for t, u in db.execute(
            select(tgl, func.sum(TransaksiItem.jumlah))
            .join(Transaksi, Transaksi.id == TransaksiItem.transaksi_id)
            .where(_LUNAS, *_rentang(mulai, sampai))
            .group_by(tgl)
        ).all()
    }


@dataclass(frozen=True)
class LaporanPenjualan:
    mulai: date
    sampai: date
    kelompok: Kelompok
    total: Periode
    per_periode: list[Periode]
    per_produk: list[ProdukTerjual] = field(default_factory=list)


def laporan_penjualan(db: Session, mulai: date, sampai: date, kelompok: Kelompok) -> LaporanPenjualan:
    """Omzet, unit, dan transaksi per periode serta per produk (US-27 KP 1-2)."""
    cek_rentang(mulai, sampai)
    harian = _harian(db, mulai, sampai)
    unit = _unit_harian(db, mulai, sampai)
    kumpul: dict[tuple[date, date], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    for t, (o, n) in harian.items():
        k = kumpul[_kunci_periode(t, kelompok, mulai, sampai)]
        k[0] += o
        k[1] += unit.get(t, 0)
        k[2] += n
        k[3] += 1
    per_periode = [Periode(a, b, *kumpul.get((a, b), [0, 0, 0, 0])) for a, b in _semua_periode(mulai, sampai, kelompok)]
    total = Periode(
        mulai,
        sampai,
        sum(p.omzet for p in per_periode),
        sum(p.unit for p in per_periode),
        sum(p.jumlah_transaksi for p in per_periode),
        sum(p.hari_buka for p in per_periode),
    )
    return LaporanPenjualan(mulai, sampai, kelompok, total, per_periode, penjualan_per_produk(db, mulai, sampai))


@dataclass(frozen=True)
class SelPerJam:
    hari: int  # 1 = Senin ... 7 = Minggu (ISO, sama dengan pengaturan.hari_tutup)
    jam: int
    rata_rata_unit: float


def penjualan_per_jam(db: Session, mulai: date, sampai: date) -> list[SelPerJam]:
    """Rata-rata unit terjual per jam untuk setiap hari dalam seminggu (US-27
    KP 3, peta warna). Pembaginya banyaknya hari buka bernama hari itu dalam
    rentang, sehingga hari tutup tidak menurunkan rata-rata. Hanya sel yang
    punya penjualan yang dikembalikan."""
    cek_rentang(mulai, sampai)
    tgl = func.date(Transaksi.waktu)
    jam = func.extract("hour", Transaksi.waktu)
    total: dict[tuple[int, int], float] = defaultdict(float)
    hari_buka: dict[int, set[date]] = defaultdict(set)
    for t, j, u in db.execute(
        select(tgl, jam, func.sum(TransaksiItem.jumlah))
        .join(Transaksi, Transaksi.id == TransaksiItem.transaksi_id)
        .where(_LUNAS, *_rentang(mulai, sampai))
        .group_by(tgl, jam)
    ).all():
        d = _tgl(t)
        h = d.isoweekday()
        total[(h, int(j))] += float(u)
        hari_buka[h].add(d)
    return [
        SelPerJam(h, j, round(u / len(hari_buka[h]), 2))
        for (h, j), u in sorted(total.items())
    ]


@dataclass(frozen=True)
class SisaProduk:
    produk: Produk
    unit: int
    nilai: int


@dataclass(frozen=True)
class PeriodeSisa:
    mulai: date
    sampai: date
    unit: int = 0
    nilai: int = 0


@dataclass(frozen=True)
class LaporanSisa:
    total_unit: int
    total_nilai: int
    per_periode: list[PeriodeSisa]
    per_produk: list[SisaProduk]


def laporan_sisa(db: Session, mulai: date, sampai: date, kelompok: Kelompok) -> LaporanSisa:
    """Produk tersisa (penyesuaian berjenis sisa, US-17) dalam unit dan rupiah
    (US-27 KP 4). Kartu stok tidak menyimpan harga, jadi nilai rupiah memakai
    harga jual produk saat laporan dibuka."""
    cek_rentang(mulai, sampai)
    tgl = func.date(PergerakanStok.waktu)
    baris = db.execute(
        select(tgl, PergerakanStok.produk_id, func.sum(-PergerakanStok.jumlah))
        .where(
            PergerakanStok.jenis == JenisPergerakan.penyesuaian,
            PergerakanStok.jenis_penyesuaian == JenisPenyesuaian.sisa,
            PergerakanStok.waktu >= _awal(mulai),
            PergerakanStok.waktu < _awal(sampai + timedelta(days=1)),
        )
        .group_by(tgl, PergerakanStok.produk_id)
    ).all()
    produk = _ambil_produk(db, [b[1] for b in baris])
    per_periode: dict[tuple[date, date], list[int]] = defaultdict(lambda: [0, 0])
    per_produk: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for t, pid, u in baris:
        u = int(u)
        nilai = u * produk[pid].harga
        k = per_periode[_kunci_periode(_tgl(t), kelompok, mulai, sampai)]
        k[0] += u
        k[1] += nilai
        per_produk[pid][0] += u
        per_produk[pid][1] += nilai
    daftar_produk = sorted(
        (SisaProduk(produk[pid], u, n) for pid, (u, n) in per_produk.items()),
        key=lambda s: (-s.nilai, -s.unit, s.produk.nama),
    )
    return LaporanSisa(
        total_unit=sum(s.unit for s in daftar_produk),
        total_nilai=sum(s.nilai for s in daftar_produk),
        per_periode=[
            PeriodeSisa(a, b, *per_periode.get((a, b), [0, 0]))
            for a, b in _semua_periode(mulai, sampai, kelompok)
        ],
        per_produk=daftar_produk,
    )


def kartu_stok(db: Session, produk_id: int, mulai: date, sampai: date) -> list[PergerakanStok]:
    """Kartu stok US-18. Urutan id mengikuti penguncian stok di API dan panel."""
    cek_rentang(mulai, sampai)
    return list(db.scalars(
        select(PergerakanStok)
        .where(
            PergerakanStok.produk_id == produk_id,
            PergerakanStok.waktu >= _awal(mulai),
            PergerakanStok.waktu < _awal(sampai + timedelta(days=1)),
        )
        .order_by(PergerakanStok.id)
    ))
