"""Endpoint untuk panel admin (PRD 8.1), dilindungi `X-Internal-Token`.

- `POST /internal/model/latih`: mengantrekan pelatihan (US-24 KP 2).
- `GET /internal/rekomendasi`: rekomendasi produksi untuk form Produksi
  (US-15 KP 2); isinya sama dengan kueri GraphQL `rekomendasiProduksi`.
- `POST /internal/graphql` (dipasang di main.py): skema GraphQL yang sama
  dengan aplikasi, untuk dashboard, prediksi, dan laporan di panel.
"""

from datetime import date

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from ..deps import DbSession, Sekarang, TokenInternal
from ..layanan import pelatihan
from ..layanan import rekomendasi as layanan_rekomendasi
from ..models import MetodePrediksi, PemicuPelatihan, StatusPelatihan

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[TokenInternal])


class LatihIn(BaseModel):
    dipicu_oleh: str | None = Field(default=None, max_length=100, description="Nama admin panel")


class LatihOut(BaseModel):
    model_versi_id: int
    versi: str = Field(description='Label versi, mis. "v3"')
    status: StatusPelatihan


class RekomendasiOut(BaseModel):
    produk_id: int
    nama: str
    kategori: str
    tanggal: date
    prediksi: float
    prediksi_bulat: int
    simpangan_galat: float
    faktor_pengaman: float
    kebutuhan: int
    pengaman: int
    stok_layak_jual: int
    jumlah: int
    metode: MetodePrediksi


@router.post(
    "/model/latih",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=LatihOut,
    responses={409: {"description": "Sudah ada pelatihan yang antre atau berjalan"}},
)
def latih(db: DbSession, sekarang: Sekarang, data: LatihIn | None = None):
    """Mengantrekan pelatihan manual. Worker mengambilnya dalam beberapa detik;
    panel memantau statusnya dari tabel `model_versi`."""
    try:
        mv = pelatihan.antrekan(db, PemicuPelatihan.manual, data.dipicu_oleh if data else None, sekarang)
    except pelatihan.PelatihanSedangBerjalan as e:
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            {
                "pesan": str(e),
                "model_versi_id": e.model_versi.id if e.model_versi else None,
                "versi": e.model_versi.versi if e.model_versi else None,
            },
        ) from None
    return LatihOut(model_versi_id=mv.id, versi=mv.versi, status=mv.status)


@router.get("/rekomendasi", response_model=list[RekomendasiOut])
def rekomendasi(db: DbSession, sekarang: Sekarang, tanggal: date | None = None):
    """Rekomendasi produksi per produk untuk `tanggal` (bawaan hari ini),
    jumlah terbesar dulu. Kosong bila tanggal itu belum diprediksi."""
    return [
        RekomendasiOut(
            produk_id=r.produk.id,
            nama=r.produk.nama,
            kategori=r.produk.kategori.nama,
            tanggal=r.tanggal,
            prediksi=r.prediksi,
            prediksi_bulat=r.prediksi_bulat,
            simpangan_galat=r.simpangan_galat,
            faktor_pengaman=r.faktor_pengaman,
            kebutuhan=r.kebutuhan,
            pengaman=r.pengaman,
            stok_layak_jual=r.stok_layak_jual,
            jumlah=r.jumlah,
            metode=r.metode,
        )
        for r in layanan_rekomendasi.hitung(db, tanggal or sekarang.date())
    ]
