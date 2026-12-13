from typing import Annotated

from fastapi import APIRouter, Query, Request

from ..deps import DbSession, UserAktif
from ..layanan import katalog
from ..models import Produk
from ..schemas import KategoriOut, ProdukOut, StokOut

router = APIRouter(tags=["katalog"])


def foto_url(request: Request, produk: Produk) -> str | None:
    """URL lengkap foto produk (DESAIN-TEKNIS 2.2).

    Dibentuk dari alamat yang dipakai klien untuk memanggil API, sehingga
    emulator (10.0.2.2) dan ponsel di jaringan lokal (192.168.x.x) sama-sama
    mendapat URL yang bisa mereka buka.
    """
    if not produk.foto:
        return None
    return str(request.url_for("media", path=produk.foto))


@router.get("/kategori", response_model=list[KategoriOut])
def daftar_kategori(db: DbSession, _: UserAktif):
    """Kategori aktif untuk filter katalog, terurut `urutan` lalu nama."""
    return katalog.daftar_kategori(db)


@router.get("/produk", response_model=list[ProdukOut])
def daftar_produk(
    request: Request,
    db: DbSession,
    _: UserAktif,
    q: Annotated[str | None, Query(max_length=100, description="Bagian nama produk")] = None,
    kategori_id: int | None = None,
):
    """Katalog kasir (US-06): produk aktif dari kategori aktif, terurut nama,
    beserta stok saat ini dan URL foto. Dikirim sekaligus tanpa paginasi."""
    return [
        ProdukOut(
            id=p.id,
            nama=p.nama,
            kategori_id=p.kategori_id,
            harga=p.harga,
            stok=p.stok,
            foto_url=foto_url(request, p),
        )
        for p in katalog.daftar_produk(db, q, kategori_id)
    ]


@router.get("/stok", response_model=list[StokOut])
def daftar_stok(db: DbSession, _: UserAktif):
    """Stok semua produk yang dijual, stok terkecil lebih dulu (US-19)."""
    return [
        StokOut(id=p.id, nama=p.nama, kategori=p.kategori.nama, stok=p.stok)
        for p in katalog.daftar_produk(db, urut_stok=True)
    ]
