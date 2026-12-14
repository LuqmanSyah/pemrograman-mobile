"""Rekomendasi produksi (PRD 5.7, US-21, US-15 KP 2).

    R(i,t) = max(0, ceil(ŷ(i,t) + k × σ(i)) − S(i,t))

Satu-satunya tempat rumus ini dihitung untuk sistem yang berjalan: dipakai
GraphQL (aplikasi dan panel lewat /internal/graphql) dan
`GET /internal/rekomendasi` (form Produksi panel), sehingga angkanya sama di
semua layar (UAT-14). Simulasi KS-2 di `app/ml/simulasi.py` memakai rumus yang
sama; kesamaannya dijaga tes.

ŷ dan σ dibaca dari tabel `prediksi` yang diisi worker, dan k dibaca dari
pengaturan saat diminta, sehingga perubahan faktor pengaman langsung berlaku
tanpa melatih ulang (US-25 KP 2).
"""

import math
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from ..models import Kategori, MetodePrediksi, Pengaturan, Prediksi, Produk

FAKTOR_PENGAMAN_BAWAAN = 0.5


def ceil_aman(x: float) -> int:
    """Pembulatan ke atas yang kebal galat pecahan biner (61.000000000001 -> 61)."""
    return math.ceil(round(x, 9))


def stok_layak_jual(produk: Produk) -> int:
    """S(i,t): 0 untuk produk berumur simpan 1 hari (sisa kemarin tidak dijual
    lagi), stok saat ini untuk produk lain."""
    return 0 if produk.umur_simpan_hari <= 1 else produk.stok


def hitung_jumlah(prediksi: float, sigma: float, k: float, stok_layak: int) -> int:
    return max(0, ceil_aman(prediksi + k * sigma) - stok_layak)


def faktor_pengaman(db: Session) -> float:
    nilai = db.scalar(select(Pengaturan.faktor_pengaman).where(Pengaturan.id == 1))
    return float(nilai if nilai is not None else Decimal(str(FAKTOR_PENGAMAN_BAWAAN)))


@dataclass(frozen=True)
class Rekomendasi:
    produk: Produk
    tanggal: date
    prediksi: float  # ŷ
    simpangan_galat: float  # σ
    faktor_pengaman: float  # k
    metode: MetodePrediksi
    model_versi_id: int | None

    @property
    def kebutuhan(self) -> int:
        """ceil(ŷ + k·σ): jumlah yang perlu tersedia di etalase."""
        return ceil_aman(self.prediksi + self.faktor_pengaman * self.simpangan_galat)

    @property
    def prediksi_bulat(self) -> int:
        return round(self.prediksi)

    @property
    def pengaman(self) -> int:
        """Tambahan di atas prediksi yang dibulatkan, sehingga tampilan
        "prediksi + pengaman − stok layak = rekomendasi" selalu cocok."""
        return self.kebutuhan - self.prediksi_bulat

    @property
    def stok_layak_jual(self) -> int:
        return stok_layak_jual(self.produk)

    @property
    def jumlah(self) -> int:
        return max(0, self.kebutuhan - self.stok_layak_jual)


def hari_tutup(db: Session) -> set[int]:
    """Hari tutup mingguan (ISO 1-7) dari pengaturan, dibaca setiap kali agar
    perubahan di panel langsung berlaku tanpa melatih ulang."""
    return set(db.scalar(select(Pengaturan.hari_tutup).where(Pengaturan.id == 1)) or [])


def prediksi_tanggal(db: Session, tanggal: date) -> list[Prediksi]:
    """Prediksi produk yang dijual (produk dan kategorinya aktif) untuk satu
    tanggal, beserta produknya. Kosong bila tanggal itu hari tutup menurut
    pengaturan saat ini, meski worker sempat memprediksinya sebelum hari
    tutup diubah."""
    if tanggal.isoweekday() in hari_tutup(db):
        return []
    return list(
        db.scalars(
            select(Prediksi)
            .join(Prediksi.produk)
            .join(Produk.kategori)
            .options(contains_eager(Prediksi.produk).contains_eager(Produk.kategori))
            .where(Prediksi.tanggal == tanggal, Produk.aktif.is_(True), Kategori.aktif.is_(True))
        ).all()
    )


def hitung(db: Session, tanggal: date) -> list[Rekomendasi]:
    """Rekomendasi produk yang punya prediksi untuk `tanggal`, terurut dari
    jumlah terbesar (US-21 KP 3). Produk dengan kebutuhan 0 (tidak ada
    permintaan yang diperkirakan) tidak ditampilkan. Kosong bila tanggal itu
    belum diprediksi atau termasuk hari tutup."""
    k = faktor_pengaman(db)
    hasil = [
        Rekomendasi(
            produk=p.produk,
            tanggal=tanggal,
            prediksi=p.nilai,
            simpangan_galat=p.simpangan_galat,
            faktor_pengaman=k,
            metode=p.metode,
            model_versi_id=p.model_versi_id,
        )
        for p in prediksi_tanggal(db, tanggal)
    ]
    hasil = [r for r in hasil if r.kebutuhan > 0]
    hasil.sort(key=lambda r: (-r.jumlah, -r.prediksi, r.produk.nama))
    return hasil
