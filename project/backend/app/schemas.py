from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import MetodeBayar, Peran, StatusTransaksi

# ---------------------------------------------------------------------------
# Pengguna dan autentikasi
# ---------------------------------------------------------------------------


class UserOut(BaseModel):
    """Profil yang boleh dilihat klien. `password_hash` sengaja tidak ada."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    email: str
    # Menentukan layar awal dan menu navigasi di aplikasi (US-01 KP 1).
    peran: Peran


class Token(BaseModel):
    access_token: str
    # Dipakai klien untuk meminta pasangan token baru lewat /auth/refresh.
    refresh_token: str
    token_type: str = "bearer"


class RefreshInput(BaseModel):
    refresh_token: str = Field(min_length=1)


# ---------------------------------------------------------------------------
# Katalog dan stok (US-06, US-19)
# ---------------------------------------------------------------------------


class KategoriOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    urutan: int


class ProdukOut(BaseModel):
    id: int
    nama: str
    kategori_id: int
    harga: int
    stok: int
    # URL lengkap /media/<produk.foto>, atau null bila tidak berfoto
    # (aplikasi menampilkan gambar pengganti).
    foto_url: str | None


class StokOut(BaseModel):
    id: int
    nama: str
    kategori: str
    stok: int


# ---------------------------------------------------------------------------
# Transaksi (US-08 sampai US-10)
# ---------------------------------------------------------------------------


class ItemPesananIn(BaseModel):
    produk_id: int = Field(gt=0)
    jumlah: int = Field(gt=0, le=9999)


class TransaksiIn(BaseModel):
    """Harga dan total tidak dikirim aplikasi; server menghitungnya sendiri."""

    metode: MetodeBayar
    # Wajib untuk tunai (US-08 KP 1); tidak dipakai untuk non-tunai.
    uang_diterima: int | None = Field(default=None, ge=0)
    item: list[ItemPesananIn] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def cek_uang(self):
        if self.metode == MetodeBayar.tunai and self.uang_diterima is None:
            raise ValueError("Uang diterima wajib diisi untuk pembayaran tunai")
        return self


class KasirRingkas(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str


class ItemStrukOut(BaseModel):
    produk_id: int
    nama: str
    jumlah: int
    harga: int
    subtotal: int


class PembayaranOut(BaseModel):
    """Diisi untuk non-tunai (M6): halaman Snap yang dibuka di WebView."""

    redirect_url: str
    kedaluwarsa_pada: datetime


class StrukOut(BaseModel):
    """Balasan POST /transaksi dan GET /transaksi/{id} (US-09)."""

    id: int
    nomor: str
    waktu: datetime
    kasir: KasirRingkas
    metode: MetodeBayar
    status: StatusTransaksi
    item: list[ItemStrukOut]
    total: int
    uang_diterima: int | None
    # uang_diterima - total; tidak disimpan di basis data.
    kembalian: int | None
    pembayaran: PembayaranOut | None


class TransaksiRingkasOut(BaseModel):
    """Satu baris riwayat (US-10 KP 3)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nomor: str
    waktu: datetime
    kasir: KasirRingkas
    total: int
    metode: MetodeBayar
    status: StatusTransaksi


class ProdukKurang(BaseModel):
    produk_id: int
    nama: str
    # Jumlah yang masih bisa dijual (0 bila habis atau tidak dijual lagi).
    stok: int
    diminta: int


class GalatStokKurang(BaseModel):
    """Isi `detail` balasan 409 saat stok tidak cukup."""

    pesan: str
    produk: list[ProdukKurang]
