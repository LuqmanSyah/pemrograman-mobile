import enum
import re
from datetime import date, datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from .models import Tipe

KATEGORI_PENGELUARAN = ["Makan", "Transport", "Belajar", "Hiburan", "Lainnya"]

# ---------------------------------------------------------------------------
# Pengguna dan autentikasi
# ---------------------------------------------------------------------------

# Aturan yang sama dipakai form Flutter (lib/utils/validasi.dart).
PASSWORD_MIN = 8
PASSWORD_MAKS = 72


def cek_kekuatan_password(v: str) -> str:
    """Latihan 3: password wajib memuat minimal satu huruf dan satu angka."""
    if not re.search(r"[A-Za-z]", v) or not re.search(r"[0-9]", v):
        raise ValueError("password harus mengandung minimal satu huruf dan satu angka")
    return v


# Panjang dicek lebih dulu, lalu isi (huruf + angka).
PasswordKuat = Annotated[
    str,
    Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAKS),
    AfterValidator(cek_kekuatan_password),
]


class UserCreate(BaseModel):
    nama: str = Field(min_length=1, max_length=100, examples=["Budi"])
    email: EmailStr = Field(examples=["budi@contoh.id"])
    password: PasswordKuat = Field(examples=["rahasia123"])

    @field_validator("nama")
    @classmethod
    def nama_tidak_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("nama wajib diisi")
        return v


class UserOut(BaseModel):
    """Profil yang boleh dilihat klien. `password_hash` sengaja tidak ada."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nama: str
    email: str
    target_harian: int


class Token(BaseModel):
    access_token: str
    # Tugas: dipakai klien untuk meminta access token baru lewat /auth/refresh.
    refresh_token: str
    token_type: str = "bearer"


class RefreshInput(BaseModel):
    refresh_token: str = Field(min_length=1)


class GantiPassword(BaseModel):
    """Latihan 1: badan POST /auth/ganti-password."""

    password_lama: str = Field(min_length=1, examples=["rahasia123"])
    password_baru: PasswordKuat = Field(examples=["rahasiaBaru456"])

    @model_validator(mode="after")
    def harus_berbeda(self):
        if self.password_baru == self.password_lama:
            raise ValueError("password baru harus berbeda dari password lama")
        return self


# ---------------------------------------------------------------------------
# Kegiatan
# ---------------------------------------------------------------------------


class KegiatanBase(BaseModel):
    judul: str = Field(min_length=1, max_length=100, examples=["Makan siang"])
    tanggal: date = Field(examples=["2026-10-06"])
    selesai: bool = False
    tipe: Tipe = Tipe.tanpa
    nominal: int = Field(default=0, ge=0, examples=[15000])
    kategori: str = Field(default="-", examples=["Makan"])


class KegiatanInput(KegiatanBase):
    """Data dari klien untuk POST dan PUT. Aturan bisnis modul 7 dicek di sini."""

    @field_validator("judul")
    @classmethod
    def judul_tidak_kosong(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("judul wajib diisi")
        return v

    @model_validator(mode="after")
    def cek_aturan_bisnis(self):
        if self.tipe == Tipe.tanpa:
            self.nominal = 0
            self.kategori = "-"
            return self
        if self.nominal <= 0:
            raise ValueError("nominal wajib lebih dari 0 untuk pemasukan/pengeluaran")
        if self.tipe == Tipe.pemasukan:
            self.kategori = "-"
        elif self.kategori not in KATEGORI_PENGELUARAN:
            raise ValueError(
                "kategori pengeluaran harus salah satu dari: " + ", ".join(KATEGORI_PENGELUARAN)
            )
        return self


class KegiatanPatch(BaseModel):
    """PATCH: semua field opsional, hanya yang dikirim yang diubah."""

    judul: str | None = None
    tanggal: date | None = None
    selesai: bool | None = None
    tipe: Tipe | None = None
    nominal: int | None = None
    kategori: str | None = None


class KegiatanOut(KegiatanBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class Urutan(str, enum.Enum):
    """Nilai parameter `urut` pada GET /kegiatan."""

    terbaru = "terbaru"
    terlama = "terlama"


# ---------------------------------------------------------------------------
# Laporan
# ---------------------------------------------------------------------------


class KategoriTotal(BaseModel):
    kategori: str = Field(examples=["Makan"])
    total: int = Field(examples=[15000])


class RingkasanHari(BaseModel):
    """Ringkasan satu tanggal. Dipakai /laporan/rentang (satu item per hari)."""

    tanggal: date = Field(examples=["2026-10-06"])
    jumlah_kegiatan: int = Field(examples=[4])
    selesai: int = Field(description="Jumlah kegiatan yang sudah dicentang", examples=[2])
    pemasukan: int = Field(description="Rencana: semua pemasukan", examples=[50000])
    pengeluaran: int = Field(description="Rencana: semua pengeluaran", examples=[25000])
    tabungan: int = Field(description="pemasukan - pengeluaran", examples=[25000])
    pemasukan_selesai: int = Field(
        description="Realisasi: pemasukan yang sudah selesai", examples=[0]
    )
    pengeluaran_selesai: int = Field(
        description="Realisasi: pengeluaran yang sudah selesai", examples=[25000]
    )


class LaporanHarian(RingkasanHari):
    """Ringkasan satu tanggal + pengeluaran per kategori (terbesar dulu)."""

    per_kategori: list[KategoriTotal]
