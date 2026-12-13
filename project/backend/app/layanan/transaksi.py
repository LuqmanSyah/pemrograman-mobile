"""Transaksi kasir (US-08 sampai US-10, DESAIN-TEKNIS 6.1).

Router hanya menerjemahkan HTTP; semua aturan ada di sini sehingga bisa diuji
tanpa HTTP, termasuk uji penguncian di MySQL (`tests/test_penguncian_mysql.py`).
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session, selectinload

from ..models import (
    JenisPergerakan,
    MetodeBayar,
    Peran,
    StatusTransaksi,
    SumberTransaksi,
    Transaksi,
    TransaksiItem,
    User,
)
from . import stok
from .stok import Kekurangan, StokTidakCukup

# Kode galat MySQL untuk deadlock dan habis waktu menunggu kunci. Dengan kunci
# terurut id keduanya seharusnya tidak terjadi, tetapi bila terjadi transaksi
# diulang dari awal, sama dengan `DB::transaction(..., attempts: 3)` di panel.
_GALAT_DIULANG = {1213, 1205}
_PERCOBAAN = 3


@dataclass(frozen=True)
class ItemPesanan:
    produk_id: int
    jumlah: int


class UangKurang(ValueError):
    def __init__(self, total: int):
        self.total = total
        super().__init__(f"Uang diterima kurang dari total belanja Rp{total:,}".replace(",", "."))


class KunciSudahDipakai(ValueError):
    """Idempotency-Key yang sama dikirim dengan isi transaksi berbeda atau oleh
    akun lain. Aplikasi membuat kunci baru setiap isi keranjang berubah, jadi
    ini hanya terjadi bila ada kesalahan di klien."""

    def __init__(self):
        super().__init__("Kunci idempoten sudah dipakai untuk transaksi lain")


def gabungkan(item: Sequence[ItemPesanan]) -> dict[int, int]:
    """produk_id -> jumlah. Produk yang sama digabung menjadi satu baris
    (pasangan transaksi_id, produk_id unik), urutan kemunculan pertama dijaga."""
    hasil: dict[int, int] = {}
    for i in item:
        hasil[i.produk_id] = hasil.get(i.produk_id, 0) + i.jumlah
    return hasil


def nomor_transaksi(waktu: datetime, transaksi_id: int) -> str:
    """`TRX-YYYYMMDD-<id>`, id minimal 4 digit (wireframe M07: TRX-20261213-0041).
    Unik karena id unik; tanggal hanya memudahkan dibaca."""
    return f"TRX-{waktu:%Y%m%d}-{transaksi_id:04d}"


def _cari_kunci(db: Session, kunci: str) -> Transaksi | None:
    return db.scalar(
        select(Transaksi)
        .where(Transaksi.kunci_idempoten == kunci)
        .options(selectinload(Transaksi.item))
        .execution_options(populate_existing=True)
    )


def _ulangan(lama: Transaksi, kasir: User, pesanan: dict[int, int]) -> Transaksi:
    """Kiriman ulang dengan kunci yang sama: balas transaksi yang sudah ada,
    asalkan memang transaksi yang sama."""
    isi_lama = {i.produk_id: i.jumlah for i in lama.item}
    if lama.kasir_id != kasir.id or isi_lama != pesanan:
        raise KunciSudahDipakai()
    return lama


def buat_tunai(
    db: Session,
    kasir: User,
    kunci: str,
    item: Sequence[ItemPesanan],
    uang_diterima: int,
) -> tuple[Transaksi, bool]:
    """Menyimpan transaksi tunai dan mengurangi stok dalam satu transaksi
    basis data. Mengembalikan (transaksi, baru); `baru` False berarti kunci
    idempoten sudah pernah dipakai dan transaksi lama yang dibalas.

    Melempar `StokTidakCukup` (semua produk yang kurang atau tidak dijual
    lagi), `UangKurang`, atau `KunciSudahDipakai`. Tidak ada yang tersimpan
    bila salah satunya terjadi.
    """
    pesanan = gabungkan(item)
    if not pesanan:
        raise ValueError("Keranjang kosong")

    for percobaan in range(1, _PERCOBAAN + 1):
        # Akhiri transaksi baca yang dibuka dependency (membaca akun kasir).
        # Di REPEATABLE READ, snapshot dibuat pada bacaan biasa pertama; snapshot
        # baru harus dibuat SETELAH baris produk terkunci, agar transaksi kasir
        # lain yang baru saja selesai (termasuk kiriman kembar dengan kunci
        # sama) terlihat.
        db.commit()
        try:
            hasil = _buat_tunai_sekali(db, kasir, kunci, pesanan, uang_diterima)
            db.commit()
            return hasil
        except IntegrityError as e:
            db.rollback()
            # Kiriman kembar yang lolos bersamaan: salah satunya menabrak
            # UNIQUE kunci_idempoten. Balas transaksi milik kiriman pertama.
            lama = _cari_kunci(db, kunci)
            if lama is None:
                raise e
            return _ulangan(lama, kasir, pesanan), False
        except OperationalError as e:
            db.rollback()
            kode = getattr(e.orig, "args", [None])[0]
            if kode not in _GALAT_DIULANG or percobaan == _PERCOBAAN:
                raise
        except Exception:
            db.rollback()
            raise
    raise AssertionError("tidak tercapai")


def _buat_tunai_sekali(
    db: Session, kasir: User, kunci: str, pesanan: dict[int, int], uang_diterima: int
) -> tuple[Transaksi, bool]:
    # 1. Kunci baris produk terurut id (sama dengan LayananStok panel).
    produk = stok.kunci_produk(db, pesanan.keys())

    # 2. Kunci sudah dipakai? Dibaca setelah baris terkunci: kiriman kembar
    #    yang menunggu kunci produk akan melihat transaksi kiriman pertama di
    #    sini dan tidak salah dilaporkan sebagai stok habis.
    lama = _cari_kunci(db, kunci)
    if lama is not None:
        return _ulangan(lama, kasir, pesanan), False

    # 3. Produk masih dijual dan stoknya cukup. Semua produk yang bermasalah
    #    dikumpulkan agar kasir bisa memperbaiki keranjang sekaligus.
    kurang: list[Kekurangan] = []
    for produk_id, jumlah in pesanan.items():
        p = produk.get(produk_id)
        if p is None or not p.aktif or not p.kategori.aktif:
            nama = p.nama if p is not None else f"Produk #{produk_id}"
            kurang.append(Kekurangan(produk_id, nama, 0, jumlah, dijual=False))
        elif p.stok < jumlah:
            kurang.append(Kekurangan(produk_id, p.nama, p.stok, jumlah))
    if kurang:
        raise StokTidakCukup(kurang)

    # 4. Harga dari basis data, bukan dari aplikasi (US-05 KP 3).
    total = sum(produk[i].harga * j for i, j in pesanan.items())
    if uang_diterima < total:
        raise UangKurang(total)

    # DATETIME MySQL membulatkan pecahan detik, jadi dibuang di sini agar
    # tanggal pada nomor selalu sama dengan tanggal di kolom waktu.
    waktu = datetime.now().replace(microsecond=0)
    trx = Transaksi(
        # Nomor sementara yang unik; diganti setelah id diketahui.
        nomor=f"TMP-{uuid.uuid4().hex[:26]}",
        kasir_id=kasir.id,
        waktu=waktu,
        total=total,
        metode=MetodeBayar.tunai,
        status=StatusTransaksi.lunas,
        uang_diterima=uang_diterima,
        sumber=SumberTransaksi.aplikasi,
        kunci_idempoten=kunci,
    )
    db.add(trx)
    db.flush()
    # 5. Nomor dibuat di transaksi yang sama, dari id yang baru didapat.
    trx.nomor = nomor_transaksi(waktu, trx.id)
    trx.item = [
        TransaksiItem(
            produk_id=i, jumlah=j, harga=produk[i].harga, subtotal=produk[i].harga * j
        )
        for i, j in pesanan.items()
    ]
    # 6. Kurangi stok dan catat kartu stok (satu baris per produk).
    stok.terapkan(
        db,
        [
            stok.PerubahanStok(i, JenisPergerakan.penjualan, -j, transaksi_id=trx.id)
            for i, j in pesanan.items()
        ],
        produk=produk,
        waktu=waktu,
    )
    return trx, True


def _awal_hari(tanggal: date) -> datetime:
    return datetime.combine(tanggal, time.min)


def daftar(
    db: Session, pengguna: User, tanggal: date, kasir_id: int | None = None
) -> list[Transaksi]:
    """Riwayat satu hari, terbaru dulu (US-10). Kasir selalu hanya melihat
    transaksinya sendiri; `kasir_id` hanya berlaku untuk pemilik."""
    q = (
        select(Transaksi)
        .where(
            Transaksi.waktu >= _awal_hari(tanggal),
            Transaksi.waktu < _awal_hari(tanggal + timedelta(days=1)),
        )
        .options(selectinload(Transaksi.kasir))
        .order_by(Transaksi.waktu.desc(), Transaksi.id.desc())
    )
    if pengguna.peran != Peran.pemilik:
        q = q.where(Transaksi.kasir_id == pengguna.id)
    elif kasir_id is not None:
        q = q.where(Transaksi.kasir_id == kasir_id)
    return list(db.scalars(q).all())


def ambil(db: Session, pengguna: User, transaksi_id: int) -> Transaksi | None:
    """Detail untuk struk; None bila tidak ada atau milik kasir lain (404)."""
    trx = db.scalar(
        select(Transaksi)
        .where(Transaksi.id == transaksi_id)
        .options(
            selectinload(Transaksi.kasir),
            selectinload(Transaksi.item).selectinload(TransaksiItem.produk),
            selectinload(Transaksi.pembayaran),
        )
    )
    if trx is None or (pengguna.peran != Peran.pemilik and trx.kasir_id != pengguna.id):
        return None
    return trx
