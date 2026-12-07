"""Tipe GraphQL. Isinya mengikuti app/schemas.py agar JSON-nya sama dengan REST.

Nama field tetap snake_case (`auto_camel_case=False` di schema.py), sehingga
`fromJson` di model Flutter bisa dipakai untuk REST maupun GraphQL.

Resolver boleh mengembalikan objek SQLAlchemy (`models.Kegiatan`) atau model
Pydantic (`schemas.LaporanHarian`) langsung: Strawberry membaca field-nya
dengan `getattr`.
"""

from datetime import date, datetime

import strawberry
from sqlalchemy import Select

from ..layanan import kegiatan as layanan
from ..models import Tipe as TipeModel
from ..schemas import Urutan as UrutanModel

Tipe = strawberry.enum(TipeModel, description="Jenis kegiatan")
Urutan = strawberry.enum(
    UrutanModel,
    description="terbaru: tanggal dan id terbesar dulu; terlama: kebalikannya. "
    "Kegiatan yang belum selesai tetap ditampilkan lebih dulu.",
)


@strawberry.type(description="Profil pengguna yang login")
class Pengguna:
    id: int
    nama: str
    email: str
    target_harian: int


@strawberry.type
class Kegiatan:
    id: int
    judul: str
    tanggal: date
    selesai: bool
    tipe: Tipe
    nominal: int
    kategori: str
    created_at: datetime
    updated_at: datetime


@strawberry.type(description="Satu halaman hasil query `kegiatan`")
class HalamanKegiatan:
    """Query SQL baru dijalankan saat field-nya diminta: klien yang hanya
    meminta `total` tidak ikut memuat baris kegiatan, dan sebaliknya."""

    stmt: strawberry.Private[Select]
    urut: strawberry.Private[UrutanModel]
    limit: strawberry.Private[int]
    offset: strawberry.Private[int]

    @strawberry.field(
        description="Jumlah seluruh data yang cocok dengan filter (sebelum limit/offset)"
    )
    def total(self, info: strawberry.Info) -> int:
        return layanan.hitung(info.context.db, self.stmt)

    @strawberry.field
    def items(self, info: strawberry.Info) -> list[Kegiatan]:
        return layanan.ambil_halaman(info.context.db, self.stmt, self.urut, self.limit, self.offset)


@strawberry.type
class KategoriTotal:
    kategori: str
    total: int


@strawberry.type(description="Ringkasan satu tanggal")
class RingkasanHari:
    tanggal: date
    jumlah_kegiatan: int
    selesai: int = strawberry.field(description="Jumlah kegiatan yang sudah dicentang")
    pemasukan: int = strawberry.field(description="Rencana: semua pemasukan")
    pengeluaran: int = strawberry.field(description="Rencana: semua pengeluaran")
    tabungan: int = strawberry.field(description="pemasukan - pengeluaran")
    pemasukan_selesai: int = strawberry.field(
        description="Realisasi: pemasukan yang sudah selesai"
    )
    pengeluaran_selesai: int = strawberry.field(
        description="Realisasi: pengeluaran yang sudah selesai"
    )


@strawberry.type(description="Ringkasan satu tanggal + pengeluaran per kategori")
class LaporanHarian(RingkasanHari):
    per_kategori: list[KategoriTotal] = strawberry.field(
        description="Pengeluaran per kategori, terbesar dulu"
    )


@strawberry.input(description="Data lengkap kegiatan (tambah dan ganti)")
class KegiatanInput:
    judul: str
    tanggal: date
    selesai: bool = False
    tipe: Tipe = TipeModel.tanpa
    nominal: int = 0
    kategori: str = "-"


@strawberry.input(description="Hanya field yang diisi yang diubah")
class KegiatanPatch:
    judul: str | None = strawberry.UNSET
    tanggal: date | None = strawberry.UNSET
    selesai: bool | None = strawberry.UNSET
    tipe: Tipe | None = strawberry.UNSET
    nominal: int | None = strawberry.UNSET
    kategori: str | None = strawberry.UNSET
