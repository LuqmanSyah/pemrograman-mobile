from datetime import date
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Query, Response, status

from ..deps import DbSession, UserAktif
from ..layanan import transaksi as layanan
from ..layanan.stok import StokTidakCukup
from ..models import MetodeBayar, Transaksi
from ..schemas import (
    GalatStokKurang,
    ItemStrukOut,
    KasirRingkas,
    ProdukKurang,
    StrukOut,
    TransaksiIn,
    TransaksiRingkasOut,
)

router = APIRouter(tags=["transaksi"])

_TIDAK_DITEMUKAN = "Transaksi tidak ditemukan"


def ke_struk(trx: Transaksi) -> StrukOut:
    return StrukOut(
        id=trx.id,
        nomor=trx.nomor,
        waktu=trx.waktu,
        kasir=KasirRingkas.model_validate(trx.kasir),
        metode=trx.metode,
        status=trx.status,
        item=[
            ItemStrukOut(
                produk_id=i.produk_id,
                nama=i.produk.nama,
                jumlah=i.jumlah,
                harga=i.harga,
                subtotal=i.subtotal,
            )
            for i in sorted(trx.item, key=lambda i: i.id)
        ],
        total=trx.total,
        uang_diterima=trx.uang_diterima,
        kembalian=None if trx.uang_diterima is None else trx.uang_diterima - trx.total,
        # Diisi untuk non-tunai di M6.
        pembayaran=None,
    )


@router.post(
    "/transaksi",
    response_model=StrukOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"description": "Kunci idempoten sudah pernah dipakai: struk transaksi lama"},
        400: {"description": "Uang diterima kurang dari total"},
        409: {"model": dict[str, GalatStokKurang], "description": "Stok tidak cukup"},
        422: {"description": "Format salah atau kunci idempoten dipakai untuk isi lain"},
    },
)
def buat_transaksi(
    data: TransaksiIn,
    response: Response,
    db: DbSession,
    user: UserAktif,
    idempotency_key: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=8,
            max_length=64,
            pattern=r"^[A-Za-z0-9-]+$",
            description="UUID v4 yang dibuat aplikasi sekali per percobaan pembayaran",
        ),
    ],
):
    """Membuat transaksi tunai (US-08). Stok dikurangi dalam transaksi basis
    data yang sama; harga diambil dari basis data.

    Kiriman ulang dengan `Idempotency-Key` yang sama membalas struk transaksi
    yang sudah tersimpan dengan kode 200, tanpa membuat transaksi baru.
    """
    if data.metode != MetodeBayar.tunai:
        # Midtrans dikerjakan di M6 (US-12).
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Pembayaran non-tunai belum tersedia")
    try:
        trx, baru = layanan.buat_tunai(
            db,
            user,
            idempotency_key,
            [layanan.ItemPesanan(i.produk_id, i.jumlah) for i in data.item],
            data.uang_diterima or 0,
        )
    except StokTidakCukup as e:
        detail = GalatStokKurang(
            pesan=str(e),
            produk=[
                ProdukKurang(produk_id=k.produk_id, nama=k.nama, stok=k.stok, diminta=k.diminta)
                for k in e.kekurangan
            ],
        )
        raise HTTPException(status.HTTP_409_CONFLICT, detail.model_dump()) from None
    except layanan.UangKurang as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(e)) from None
    except layanan.KunciSudahDipakai as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from None

    if not baru:
        response.status_code = status.HTTP_200_OK
    return ke_struk(layanan.ambil(db, user, trx.id))


@router.get("/transaksi", response_model=list[TransaksiRingkasOut])
def riwayat(
    db: DbSession,
    user: UserAktif,
    tanggal: Annotated[date | None, Query(description="Bawaan: hari ini (WIB)")] = None,
    kasir_id: int | None = None,
):
    """Riwayat transaksi satu hari, terbaru dulu (US-10). Kasir hanya melihat
    transaksinya sendiri; pemilik melihat semua dan dapat menyaring `kasir_id`."""
    return layanan.daftar(db, user, tanggal or date.today(), kasir_id)


@router.get(
    "/transaksi/{transaksi_id}",
    response_model=StrukOut,
    responses={404: {"description": _TIDAK_DITEMUKAN}},
)
def detail(transaksi_id: int, db: DbSession, user: UserAktif):
    """Struk satu transaksi (US-10 KP 4). Kasir lain mendapat 404."""
    trx = layanan.ambil(db, user, transaksi_id)
    if trx is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, _TIDAK_DITEMUKAN)
    return ke_struk(trx)
