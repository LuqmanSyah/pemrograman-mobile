"""Bacaan prediksi untuk layar (US-20, US-23): grafik aktual + prediksi,
daftar prediksi 7 hari, dan model aktif.

API tidak pernah menjalankan model. Semua angka prediksi dibaca dari tabel
`prediksi` yang diisi worker (PRD 5.10), dan metrik dari `model_versi.metrik`.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager

from ..ml import HORIZON  # app/ml/__init__.py hanya berisi konstanta, tanpa pandas
from ..models import (
    Kategori,
    MetodePrediksi,
    ModelVersi,
    Prediksi,
    Produk,
    StatusTransaksi,
    Transaksi,
    TransaksiItem,
)
from . import rekomendasi as layanan_rekomendasi

HARI_AKTUAL = 28  # 4 minggu terakhir (US-20 KP 2)


class ProdukTidakDitemukan(LookupError):
    pass


def model_aktif(db: Session) -> ModelVersi | None:
    return db.scalar(select(ModelVersi).where(ModelVersi.aktif.is_(True)))


hari_tutup = layanan_rekomendasi.hari_tutup


def metrik_produk(mv: ModelVersi | None, produk_id: int, metode: MetodePrediksi | str) -> dict | None:
    """WAPE/MAE/bias produk ini pada periode uji untuk metode yang dipakainya."""
    if mv is None or not mv.metrik:
        return None
    m = metode.value if isinstance(metode, MetodePrediksi) else metode
    return (mv.metrik.get("per_produk_semua") or {}).get(str(produk_id), {}).get(m)


@dataclass(frozen=True)
class TitikAktual:
    tanggal: date
    unit: int | None  # None: toko tutup (tidak ada transaksi sama sekali)


@dataclass(frozen=True)
class TitikPrediksi:
    tanggal: date
    nilai: float | None  # None: hari tutup atau belum diprediksi
    simpangan_galat: float | None
    rekomendasi: int | None
    tutup: bool


@dataclass(frozen=True)
class GrafikPrediksi:
    produk: Produk
    metode: MetodePrediksi | None
    wape: float | None
    aktual: list[TitikAktual]
    prediksi: list[TitikPrediksi]


def _tgl(nilai) -> date:
    return nilai if isinstance(nilai, date) else date.fromisoformat(str(nilai)[:10])


def _hari_buka(db: Session, mulai: date, sampai: date) -> set[date]:
    tgl = func.date(Transaksi.waktu)
    return {
        _tgl(t)
        for (t,) in db.execute(
            select(tgl)
            .where(
                Transaksi.status == StatusTransaksi.lunas,
                Transaksi.waktu >= datetime.combine(mulai, time()),
                Transaksi.waktu < datetime.combine(sampai + timedelta(days=1), time()),
            )
            .group_by(tgl)
        ).all()
    }


def _unit_harian(db: Session, produk_id: int, mulai: date, sampai: date) -> dict[date, int]:
    tgl = func.date(Transaksi.waktu)
    return {
        _tgl(t): int(u)
        for t, u in db.execute(
            select(tgl, func.sum(TransaksiItem.jumlah))
            .join(Transaksi, Transaksi.id == TransaksiItem.transaksi_id)
            .where(
                TransaksiItem.produk_id == produk_id,
                Transaksi.status == StatusTransaksi.lunas,
                Transaksi.waktu >= datetime.combine(mulai, time()),
                Transaksi.waktu < datetime.combine(sampai + timedelta(days=1), time()),
            )
            .group_by(tgl)
        ).all()
    }


def grafik(
    db: Session, produk_id: int, hari_ini: date, hari_aktual: int = HARI_AKTUAL, horizon: int = HORIZON
) -> GrafikPrediksi:
    """Penjualan aktual `hari_aktual` hari sebelum hari ini, disambung prediksi
    `horizon` hari mulai hari ini, beserta rekomendasi per hari (wireframe P03)."""
    produk = db.get(Produk, produk_id)
    if produk is None:
        raise ProdukTidakDitemukan("Produk tidak ditemukan")

    mulai = hari_ini - timedelta(days=hari_aktual)
    kemarin = hari_ini - timedelta(days=1)
    buka = _hari_buka(db, mulai, kemarin)
    unit = _unit_harian(db, produk_id, mulai, kemarin)
    aktual = [
        TitikAktual(t, unit.get(t, 0) if t in buka else None)
        for t in (mulai + timedelta(days=i) for i in range(hari_aktual))
    ]

    akhir = hari_ini + timedelta(days=horizon - 1)
    baris = {
        p.tanggal: p
        for p in db.scalars(
            select(Prediksi).where(
                Prediksi.produk_id == produk_id, Prediksi.tanggal.between(hari_ini, akhir)
            )
        ).all()
    }
    k = layanan_rekomendasi.faktor_pengaman(db)
    stok_layak = layanan_rekomendasi.stok_layak_jual(produk)
    tutup = hari_tutup(db)
    prediksi = []
    for i in range(horizon):
        t = hari_ini + timedelta(days=i)
        # Hari tutup menurut pengaturan saat ini tidak diprediksi, termasuk
        # baris lama yang dihitung sebelum hari tutup diubah.
        p = None if t.isoweekday() in tutup else baris.get(t)
        prediksi.append(
            TitikPrediksi(
                tanggal=t,
                nilai=p.nilai if p else None,
                simpangan_galat=p.simpangan_galat if p else None,
                rekomendasi=layanan_rekomendasi.hitung_jumlah(p.nilai, p.simpangan_galat, k, stok_layak) if p else None,
                tutup=t.isoweekday() in tutup,
            )
        )
    metode = next((p.metode for p in sorted(baris.values(), key=lambda p: p.tanggal)), None)
    m = metrik_produk(model_aktif(db), produk_id, metode) if metode else None
    return GrafikPrediksi(produk, metode, m.get("wape") if m else None, aktual, prediksi)


@dataclass(frozen=True)
class PrediksiProduk:
    produk: Produk
    metode: MetodePrediksi
    hari: list[TitikPrediksi]

    @property
    def total(self) -> float:
        return sum(h.nilai or 0 for h in self.hari)


def daftar(db: Session, hari_ini: date, horizon: int = HORIZON) -> list[PrediksiProduk]:
    """Prediksi `horizon` hari untuk semua produk yang dijual, total terbesar
    lebih dulu (tab "Prediksi 7 hari" di aplikasi dan panel)."""
    akhir = hari_ini + timedelta(days=horizon - 1)
    baris = db.scalars(
        select(Prediksi)
        .join(Prediksi.produk)
        .join(Produk.kategori)
        .options(contains_eager(Prediksi.produk).contains_eager(Produk.kategori))
        .where(Prediksi.tanggal.between(hari_ini, akhir), Produk.aktif.is_(True), Kategori.aktif.is_(True))
    ).all()
    per_produk: dict[int, dict[date, Prediksi]] = defaultdict(dict)
    for p in baris:
        per_produk[p.produk_id][p.tanggal] = p
    tutup = hari_tutup(db)
    hasil = []
    for rows in per_produk.values():
        pertama = min(rows.values(), key=lambda p: p.tanggal)
        hari = []
        for i in range(horizon):
            t = hari_ini + timedelta(days=i)
            p = None if t.isoweekday() in tutup else rows.get(t)
            hari.append(
                TitikPrediksi(
                    t, p.nilai if p else None, p.simpangan_galat if p else None, None, t.isoweekday() in tutup
                )
            )
        hasil.append(PrediksiProduk(pertama.produk, pertama.metode, hari))
    hasil.sort(key=lambda r: (-r.total, r.produk.nama))
    return hasil


def dihitung_pada(db: Session) -> datetime | None:
    """Waktu prediksi terakhir disimpan worker ("prediksi dihitung 12 Des, 23.06")."""
    return db.scalar(select(func.max(Prediksi.dibuat_pada)))
