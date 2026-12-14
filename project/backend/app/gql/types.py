"""Tipe GraphQL (DESAIN-TEKNIS 5.3). Nama field camelCase (bawaan Strawberry).

Resolver mengembalikan objek dari `app/layanan/` atau model SQLAlchemy apa
adanya; Strawberry membaca field-nya dengan `getattr`, termasuk `@property`
seperti `Rekomendasi.jumlah`. Perhitungan tidak dilakukan di sini.
"""

from datetime import date, datetime, timedelta
from typing import NewType

import strawberry

from .. import models
from ..layanan import rekomendasi as layanan_rekomendasi
from ..layanan import ringkasan
from ..layanan import risiko as layanan_risiko

MetodePrediksi = strawberry.enum(
    models.MetodePrediksi,
    description="model = LightGBM; selain itu metode pembanding (label \"pembanding\", US-20 KP 3)",
)
MetodeBayar = strawberry.enum(models.MetodeBayar)
JenisPergerakan = strawberry.enum(models.JenisPergerakan)
JenisPenyesuaian = strawberry.enum(models.JenisPenyesuaian)
StatusPelatihan = strawberry.enum(models.StatusPelatihan)
PemicuPelatihan = strawberry.enum(models.PemicuPelatihan)
Kelompok = strawberry.enum(ringkasan.Kelompok, description="Pengelompokan laporan per periode")

MAKS_HARI_GRAFIK = 90

# Omzet satu tahun data impor melampaui batas Int GraphQL (2.147.483.647).
# Angka tetap dikirim sebagai bilangan bulat JSON ke PHP dan Dart.
Rupiah = NewType("Rupiah", int)


def _nama_kategori(root: models.Produk) -> str:
    return root.kategori.nama


@strawberry.type(description="Produk (ringkas)")
class Produk:
    id: int
    nama: str
    harga: int
    stok: int
    umur_simpan_hari: int
    aktif: bool
    kategori: str = strawberry.field(resolver=_nama_kategori)


# ---------------------------------------------------------------------------
# Dashboard dan laporan
# ---------------------------------------------------------------------------


@strawberry.type(description="Ringkasan penjualan lunas satu hari")
class RingkasanHari:
    tanggal: date
    omzet: Rupiah
    jumlah_transaksi: int
    jumlah_non_tunai: int
    rata_rata_transaksi: Rupiah


@strawberry.type
class TitikOmzet:
    tanggal: date
    omzet: Rupiah
    jumlah_transaksi: int


@strawberry.type
class ProdukTerjual:
    produk: Produk
    unit: int
    omzet: Rupiah


@strawberry.type
class PorsiMetode:
    metode: MetodeBayar
    jumlah_transaksi: int
    omzet: Rupiah


@strawberry.type(description="Produk berisiko habis sebelum tutup (PRD 5.9)")
class RisikoHabis:
    produk: Produk
    stok: int
    prediksi_hari_ini: float
    sisa_permintaan: float = strawberry.field(description="ŷ × sisa proporsi jam")
    perkiraan_terjual: int = strawberry.field(description="Sisa permintaan dibulatkan ke atas")
    selisih: int = strawberry.field(description="stok − perkiraanTerjual (negatif)")


@strawberry.type(description="Rekomendasi produksi (PRD 5.7)")
class Rekomendasi:
    produk: Produk
    tanggal: date
    prediksi: float
    prediksi_bulat: int
    simpangan_galat: float
    faktor_pengaman: float
    kebutuhan: int = strawberry.field(description="ceil(prediksi + k·σ)")
    pengaman: int = strawberry.field(description="kebutuhan − prediksiBulat")
    stok_layak_jual: int
    jumlah: int = strawberry.field(description="max(0, kebutuhan − stokLayakJual)")
    metode: MetodePrediksi


@strawberry.type(description="Dashboard satu tanggal (US-26, US-28). Setiap field dihitung hanya bila diminta.")
class Dashboard:
    db: strawberry.Private[object]
    tanggal: date
    sekarang: strawberry.Private[datetime]
    _cache: strawberry.Private[dict]

    def _hari(self) -> ringkasan.RingkasanHari:
        if "hari" not in self._cache:
            self._cache["hari"] = ringkasan.ringkasan_hari(self.db, self.tanggal)
        return self._cache["hari"]

    @strawberry.field
    def omzet(self) -> Rupiah:
        return self._hari().omzet

    @strawberry.field
    def jumlah_transaksi(self) -> int:
        return self._hari().jumlah_transaksi

    @strawberry.field
    def jumlah_non_tunai(self) -> int:
        return self._hari().jumlah_non_tunai

    @strawberry.field
    def rata_rata_transaksi(self) -> Rupiah:
        return self._hari().rata_rata_transaksi

    @strawberry.field(description="Hari yang sama minggu lalu, sebagai pembanding")
    def pembanding(self) -> RingkasanHari:
        return ringkasan.ringkasan_hari(self.db, self.tanggal - timedelta(days=7))

    @strawberry.field(description='Waktu transaksi lunas terakhir ("sampai 09.41")')
    def data_sampai(self) -> datetime | None:
        return ringkasan.transaksi_terakhir(self.db, self.tanggal)

    @strawberry.field(description="Omzet per hari sampai tanggal ini; 7 di aplikasi, 30 di panel")
    def omzet_harian(self, hari: int = 7) -> list[TitikOmzet]:
        return ringkasan.omzet_harian(self.db, self.tanggal, max(1, min(hari, MAKS_HARI_GRAFIK)))

    @strawberry.field
    def produk_terlaris(self, batas: int = 5) -> list[ProdukTerjual]:
        return ringkasan.produk_terlaris(self.db, self.tanggal, max(1, min(batas, 50)))

    @strawberry.field
    def metode_pembayaran(self) -> list[PorsiMetode]:
        return ringkasan.porsi_metode(self.db, self.tanggal)

    @strawberry.field(description="Hanya untuk hari ini; tanggal lain kosong")
    def berisiko_habis(self) -> list[RisikoHabis]:
        if self.tanggal != self.sekarang.date():
            return []
        return layanan_risiko.hitung(self.db, self.sekarang)

    @strawberry.field(description="Rekomendasi produksi untuk tanggal berikutnya")
    def rekomendasi_besok(self, batas: int | None = None) -> list[Rekomendasi]:
        hasil = layanan_rekomendasi.hitung(self.db, self.tanggal + timedelta(days=1))
        return hasil[:batas] if batas else hasil


@strawberry.type
class PergerakanStok:
    id: int
    produk_id: int
    waktu: datetime
    jenis: JenisPergerakan
    jenis_penyesuaian: JenisPenyesuaian | None
    jumlah: int
    saldo: int
    transaksi_id: int | None
    dicatat_oleh: str | None
    keterangan: str | None


@strawberry.type
class Periode:
    mulai: date
    sampai: date
    omzet: Rupiah
    unit: int
    jumlah_transaksi: int
    hari_buka: int


@strawberry.type
class LaporanPenjualan:
    mulai: date
    sampai: date
    kelompok: Kelompok
    total: Periode
    per_periode: list[Periode]
    per_produk: list[ProdukTerjual]


@strawberry.type(description="Rata-rata unit per jam; hari 1 = Senin ... 7 = Minggu")
class SelPerJam:
    hari: int
    jam: int
    rata_rata_unit: float


@strawberry.type
class PeriodeSisa:
    mulai: date
    sampai: date
    unit: int
    nilai: Rupiah


@strawberry.type
class SisaProduk:
    produk: Produk
    unit: int
    nilai: Rupiah


@strawberry.type
class LaporanSisa:
    total_unit: int
    total_nilai: Rupiah
    per_periode: list[PeriodeSisa]
    per_produk: list[SisaProduk]


# ---------------------------------------------------------------------------
# Prediksi dan model
# ---------------------------------------------------------------------------


@strawberry.type
class TitikAktual:
    tanggal: date
    unit: int | None = strawberry.field(description="null: toko tutup")


@strawberry.type
class TitikPrediksi:
    tanggal: date
    nilai: float | None = strawberry.field(description="null: hari tutup atau belum diprediksi")
    simpangan_galat: float | None
    rekomendasi: int | None
    tutup: bool


@strawberry.type(description="Penjualan aktual 4 minggu disambung prediksi 7 hari (US-20 KP 2)")
class GrafikPrediksi:
    produk: Produk
    metode: MetodePrediksi | None
    wape: float | None = strawberry.field(description="WAPE produk ini di periode uji model aktif")
    aktual: list[TitikAktual]
    prediksi: list[TitikPrediksi]


@strawberry.type
class PrediksiProduk:
    produk: Produk
    metode: MetodePrediksi
    total: float
    hari: list[TitikPrediksi]


def _metrik(root: models.ModelVersi) -> dict:
    return root.metrik or {}


@strawberry.type(description="Satu versi model (US-23)")
class ModelVersi:
    id: int
    nomor: int
    status: StatusPelatihan
    aktif: bool
    pemicu: PemicuPelatihan
    mulai_latih: datetime | None
    selesai_latih: datetime | None
    data_mulai: date | None
    data_sampai: date | None
    jumlah_data: int | None
    catatan: str | None

    @strawberry.field(description='Label versi, mis. "v3"')
    def versi(self) -> str:
        return f"v{self.nomor}"

    @strawberry.field(description="WAPE model pada periode uji (produk yang dimodelkan)")
    def wape(self) -> float | None:
        return (_metrik(self).get("ks1") or {}).get("wape_model")

    @strawberry.field
    def pembanding_terbaik(self) -> MetodePrediksi | None:
        nama = (_metrik(self).get("ks1") or {}).get("pembanding_terbaik")
        return models.MetodePrediksi(nama) if nama else None

    @strawberry.field
    def wape_pembanding_terbaik(self) -> float | None:
        return (_metrik(self).get("ks1") or {}).get("wape_pembanding_terbaik")

    @strawberry.field
    def produk_dimodelkan(self) -> int | None:
        return _metrik(self).get("produk_dimodelkan")


@strawberry.type
class Pengaturan:
    faktor_pengaman: float
    jam_pelatihan: str = strawberry.field(description='"23:00"')
    hari_tutup: list[int] = strawberry.field(description="Nomor hari ISO, 1 = Senin")
