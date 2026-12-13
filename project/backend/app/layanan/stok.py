"""Aturan penulisan stok di API (DESAIN-TEKNIS 6.2), cermin `LayananStok.php` panel.

Panel dan API sama-sama mengubah `produk.stok`, jadi keduanya memakai aturan
yang sama:

1. kunci baris produk yang terlibat dengan `SELECT ... FOR UPDATE` terurut id
   (urutan tetap mencegah deadlock antara kasir dan panel);
2. hitung saldo baru dan tolak bila negatif (NFR-07), setelah baris terkunci;
3. ubah `produk.stok` dan tambah tepat satu baris `pergerakan_stok` berisi
   saldo baru, dalam transaksi basis data yang sama (KS-3).

Bedanya dengan panel: fungsi di sini tidak membuka dan tidak menutup
transaksi. Pemanggil (mis. `layanan.transaksi`) menulis transaksi, item, dan
stok bersama-sama lalu melakukan commit sekali.

Supaya kedua sisi tidak menyimpang, skenario uji di
`admin/tests/Fixtures/skenario-stok.json` dijalankan oleh `tests/test_stok.py`
dan `admin/tests/Feature/SkenarioStokTest.php` dengan hasil yang diharapkan
sama.
"""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import JenisPenyesuaian, JenisPergerakan, PergerakanStok, Produk


class PerubahanTidakValid(ValueError):
    """Jenis dan tanda jumlah tidak sesuai aturan (sama dengan
    InvalidArgumentException di PerubahanStok.php)."""


@dataclass(frozen=True)
class PerubahanStok:
    """Satu perubahan stok yang akan menjadi satu baris kartu stok.

    Aturan jenis dan tanda jumlah diperiksa saat objek dibuat, sebelum basis
    data disentuh; CHECK di MySQL tetap menjadi pengaman terakhir.
    """

    produk_id: int
    jenis: JenisPergerakan
    # Positif menambah stok, negatif mengurangi.
    jumlah: int
    jenis_penyesuaian: JenisPenyesuaian | None = None
    transaksi_id: int | None = None
    # Nama admin untuk pencatatan dari panel; penjualan dari aplikasi dirujuk
    # lewat transaksi_id, jadi kolom ini kosong.
    dicatat_oleh: str | None = None
    keterangan: str | None = None

    def __post_init__(self) -> None:
        if self.jumlah == 0:
            raise PerubahanTidakValid("Jumlah perubahan stok tidak boleh 0.")
        if (self.jenis == JenisPergerakan.penyesuaian) != (self.jenis_penyesuaian is not None):
            raise PerubahanTidakValid(
                "Jenis penyesuaian wajib diisi untuk penyesuaian, dan hanya untuk penyesuaian."
            )
        harus_menambah = self.jenis in (JenisPergerakan.produksi, JenisPergerakan.pengembalian)
        harus_mengurangi = self.jenis == JenisPergerakan.penjualan or self.jenis_penyesuaian in (
            JenisPenyesuaian.sisa,
            JenisPenyesuaian.rusak,
        )
        if (harus_menambah and self.jumlah < 0) or (harus_mengurangi and self.jumlah > 0):
            raise PerubahanTidakValid(
                f"Tanda jumlah tidak sesuai untuk pergerakan {self.jenis.value}."
            )
        if self.jenis_penyesuaian is not None and not (self.keterangan or "").strip():
            raise PerubahanTidakValid("Alasan penyesuaian wajib diisi.")


@dataclass(frozen=True)
class Kekurangan:
    """Satu produk yang stoknya tidak cukup. `stok` adalah stok terbaru yang
    dibaca setelah baris produk terkunci."""

    produk_id: int
    nama: str
    # Jumlah yang masih bisa dijual; 0 untuk produk yang tidak dijual lagi.
    stok: int
    diminta: int
    # False bila produk atau kategorinya sudah dinonaktifkan admin.
    dijual: bool = True

    @property
    def keterangan(self) -> str:
        if not self.dijual:
            return f"{self.nama} (tidak dijual lagi)"
        return f"{self.nama} ({'habis' if self.stok == 0 else f'tersisa {self.stok}'})"


class StokTidakCukup(Exception):
    """Perubahan ditolak karena akan membuat stok negatif. Berisi semua produk
    yang kurang (panel cukup menyebut yang pertama; kasir perlu semuanya)."""

    def __init__(self, kekurangan: Sequence[Kekurangan]):
        self.kekurangan = list(kekurangan)
        super().__init__("Stok tidak cukup: " + ", ".join(k.keterangan for k in self.kekurangan))


class ProdukTidakDitemukan(LookupError):
    def __init__(self, ids: Iterable[int]):
        self.ids = sorted(ids)
        super().__init__(f"Produk tidak ditemukan: {self.ids}")


def kunci_produk(db: Session, ids: Iterable[int]) -> dict[int, Produk]:
    """`SELECT ... FROM produk WHERE id IN (...) ORDER BY id FOR UPDATE`.

    Baris dikunci sampai transaksi pemanggil selesai. Bacaan berkunci selalu
    melihat versi terbaru yang sudah di-commit, jadi stok yang terbaca di sini
    sudah memperhitungkan penjualan kasir lain yang lebih dulu selesai.
    `populate_existing` menimpa objek Produk yang mungkin sudah ada di session.
    """
    urut = sorted(set(ids))
    if not urut:
        return {}
    hasil = db.scalars(
        select(Produk)
        .where(Produk.id.in_(urut))
        .order_by(Produk.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    return {p.id: p for p in hasil}


def terapkan(
    db: Session,
    perubahan: Sequence[PerubahanStok],
    *,
    produk: dict[int, Produk] | None = None,
    waktu: datetime | None = None,
) -> list[PergerakanStok]:
    """Menerapkan [perubahan] di dalam transaksi pemanggil; tidak commit.

    [produk] boleh diisi hasil `kunci_produk` bila pemanggil sudah mengunci
    barisnya (mis. untuk memeriksa status aktif lebih dulu). Semua perubahan
    diperiksa sebelum ada yang ditulis, sehingga `StokTidakCukup` tidak
    meninggalkan perubahan sebagian di session.
    """
    if not perubahan:
        return []
    ids = {p.produk_id for p in perubahan}
    if produk is None:
        produk = kunci_produk(db, ids)
    hilang = ids - produk.keys()
    if hilang:
        raise ProdukTidakDitemukan(hilang)

    # Saldo dihitung berurutan seperti PHP, sehingga dua perubahan untuk
    # produk yang sama saling memperhitungkan.
    saldo_sementara = {i: produk[i].stok for i in ids}
    saldo_baru: list[int] = []
    kurang: dict[int, Kekurangan] = {}
    for p in perubahan:
        saldo = saldo_sementara[p.produk_id] + p.jumlah
        if saldo < 0 and p.produk_id not in kurang:
            item = produk[p.produk_id]
            kurang[p.produk_id] = Kekurangan(
                p.produk_id, item.nama, saldo_sementara[p.produk_id], -p.jumlah
            )
        saldo_sementara[p.produk_id] = saldo
        saldo_baru.append(saldo)
    if kurang:
        raise StokTidakCukup(kurang.values())

    waktu = waktu or datetime.now()
    hasil = []
    for p, saldo in zip(perubahan, saldo_baru, strict=True):
        produk[p.produk_id].stok = saldo
        baris = PergerakanStok(
            produk_id=p.produk_id,
            waktu=waktu,
            jenis=p.jenis,
            jenis_penyesuaian=p.jenis_penyesuaian,
            jumlah=p.jumlah,
            saldo=saldo,
            transaksi_id=p.transaksi_id,
            dicatat_oleh=p.dicatat_oleh[:100] if p.dicatat_oleh else None,
            keterangan=p.keterangan.strip()[:255] if p.keterangan and p.keterangan.strip() else None,
        )
        db.add(baris)
        hasil.append(baris)
    db.flush()
    return hasil
