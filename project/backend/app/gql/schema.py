"""Skema GraphQL POS (DESAIN-TEKNIS 5.3): hanya kueri, tanpa mutation.

Resolver tipis: memeriksa akses, memanggil fungsi di `app/layanan/`, lalu
mengembalikan hasilnya. Coba di browser: http://localhost:8000/graphql
(GraphiQL; isi header Authorization dengan access token pemilik).
"""

from datetime import date, datetime

import strawberry
from graphql import GraphQLError
from sqlalchemy import select
from strawberry.extensions import MaskErrors, QueryDepthLimiter
from strawberry.fastapi import GraphQLRouter
from strawberry.schema.config import StrawberryConfig

from .. import models
from ..config import settings
from ..layanan import prediksi as layanan_prediksi
from ..layanan import rekomendasi as layanan_rekomendasi
from ..layanan import ringkasan
from ..layanan import risiko as layanan_risiko
from .konteks import Info, butuh_pemilik, get_konteks, get_konteks_internal
from .types import (
    Dashboard,
    GrafikPrediksi,
    Kelompok,
    LaporanPenjualan,
    LaporanSisa,
    ModelVersi,
    Pengaturan,
    PergerakanStok,
    PrediksiProduk,
    Rekomendasi,
    RisikoHabis,
    Rupiah,
    SelPerJam,
)

MAKS_HARI_AKTUAL = 90


class InputTidakValid(ValueError):
    pass


@strawberry.type
class Query:
    @strawberry.field(description="Ringkasan satu tanggal (bawaan hari ini, WIB)")
    def dashboard(self, info: Info, tanggal: date | None = None) -> Dashboard:
        db = butuh_pemilik(info)
        sekarang = info.context.sekarang
        return Dashboard(db=db, tanggal=tanggal or sekarang.date(), sekarang=sekarang, _cache={})

    @strawberry.field(description="Rekomendasi produksi per produk, jumlah terbesar dulu (US-21)")
    def rekomendasi_produksi(self, info: Info, tanggal: date) -> list[Rekomendasi]:
        return layanan_rekomendasi.hitung(butuh_pemilik(info), tanggal)

    @strawberry.field(description="Produk berisiko habis sebelum tutup hari ini (US-22)")
    def produk_berisiko_habis(self, info: Info) -> list[RisikoHabis]:
        return layanan_risiko.hitung(butuh_pemilik(info), info.context.sekarang)

    @strawberry.field(description="Aktual beberapa hari terakhir + prediksi 7 hari satu produk (US-20)")
    def prediksi(
        self, info: Info, produk_id: int, hari: int = layanan_prediksi.HORIZON,
        hari_aktual: int = layanan_prediksi.HARI_AKTUAL,
    ) -> GrafikPrediksi:
        db = butuh_pemilik(info)
        if not 1 <= hari_aktual <= MAKS_HARI_AKTUAL:
            raise InputTidakValid(f"hariAktual harus 1-{MAKS_HARI_AKTUAL}")
        if not 1 <= hari <= layanan_prediksi.HORIZON:
            raise InputTidakValid(f"hari harus 1-{layanan_prediksi.HORIZON}")
        return layanan_prediksi.grafik(db, produk_id, info.context.sekarang.date(), hari_aktual, hari)

    @strawberry.field(description="Pergerakan dan saldo menurut urutan pencatatan kartu stok")
    def kartu_stok(self, info: Info, produk_id: int, mulai: date, sampai: date) -> list[PergerakanStok]:
        return ringkasan.kartu_stok(butuh_pemilik(info), produk_id, mulai, sampai)

    @strawberry.field(description="Prediksi 7 hari semua produk yang dijual, total terbesar dulu")
    def daftar_prediksi(self, info: Info) -> list[PrediksiProduk]:
        return layanan_prediksi.daftar(butuh_pemilik(info), info.context.sekarang.date())

    @strawberry.field(description="Waktu prediksi terakhir dihitung worker")
    def prediksi_dihitung_pada(self, info: Info) -> datetime | None:
        return layanan_prediksi.dihitung_pada(butuh_pemilik(info))

    @strawberry.field(description="Versi model yang sedang dipakai, null bila belum ada")
    def model_aktif(self, info: Info) -> ModelVersi | None:
        return layanan_prediksi.model_aktif(butuh_pemilik(info))

    @strawberry.field(description="Parameter prediksi (US-25)")
    def pengaturan(self, info: Info) -> Pengaturan:
        db = butuh_pemilik(info)
        p = db.scalar(select(models.Pengaturan).where(models.Pengaturan.id == 1))
        return Pengaturan(
            faktor_pengaman=float(p.faktor_pengaman) if p else layanan_rekomendasi.FAKTOR_PENGAMAN_BAWAAN,
            jam_pelatihan=p.jam_pelatihan.strftime("%H:%M") if p else "23:00",
            hari_tutup=list(p.hari_tutup or []) if p else [],
        )

    @strawberry.field(description="Omzet dan unit per periode dan per produk (US-27 KP 1-2)")
    def laporan_penjualan(self, info: Info, mulai: date, sampai: date, kelompok: Kelompok) -> LaporanPenjualan:
        return ringkasan.laporan_penjualan(butuh_pemilik(info), mulai, sampai, kelompok)

    @strawberry.field(description="Rata-rata unit per hari dalam seminggu dan jam (US-27 KP 3)")
    def penjualan_per_jam(self, info: Info, mulai: date, sampai: date) -> list[SelPerJam]:
        return ringkasan.penjualan_per_jam(butuh_pemilik(info), mulai, sampai)

    @strawberry.field(description="Produk tersisa dalam unit dan rupiah (US-27 KP 4)")
    def laporan_sisa(self, info: Info, mulai: date, sampai: date, kelompok: Kelompok) -> LaporanSisa:
        return ringkasan.laporan_sisa(butuh_pemilik(info), mulai, sampai, kelompok)


# Galat yang memang bagian dari alur normal (input salah, data tidak ada).
_INPUT_SALAH = (InputTidakValid, ringkasan.RentangTidakValid)
_TIDAK_ADA = (layanan_prediksi.ProdukTidakDitemukan,)


def _wajar(error: GraphQLError) -> bool:
    asli = error.original_error
    return asli is None or isinstance(asli, (GraphQLError, *_INPUT_SALAH, *_TIDAK_ADA))


class TerjemahkanGalat(MaskErrors):
    """Memberi setiap galat `extensions.code` (UNAUTHENTICATED, FORBIDDEN,
    BAD_USER_INPUT, NOT_FOUND) dan menyamarkan galat tak terduga agar detail
    server tidak bocor (pola pertemuan 10)."""

    def __init__(self) -> None:
        super().__init__(error_message="Terjadi kesalahan di server")

    def anonymise_error(self, error: GraphQLError) -> GraphQLError:
        asli = error.original_error
        if asli is None or isinstance(asli, GraphQLError):
            return error
        if isinstance(asli, _TIDAK_ADA):
            return self._ganti(error, str(asli), {"code": "NOT_FOUND"})
        if isinstance(asli, _INPUT_SALAH):
            return self._ganti(error, str(asli), {"code": "BAD_USER_INPUT"})
        return self._ganti(error, self.error_message, {"code": "INTERNAL_SERVER_ERROR"})

    @staticmethod
    def _ganti(error: GraphQLError, pesan: str, extensions: dict) -> GraphQLError:
        return GraphQLError(
            pesan, nodes=error.nodes, source=error.source, positions=error.positions,
            path=error.path, extensions=extensions,
        )


class SchemaPos(strawberry.Schema):
    def process_errors(self, errors, execution_context=None) -> None:
        """Hanya galat tak terduga yang dicatat ke log beserta traceback."""
        super().process_errors([e for e in errors if not _wajar(e)], execution_context)


schema = SchemaPos(
    query=Query,
    config=StrawberryConfig(scalar_map={
        Rupiah: strawberry.scalar(name="Rupiah", serialize=int, parse_value=int),
    }),
    extensions=[TerjemahkanGalat, lambda: QueryDepthLimiter(max_depth=6)],
)

# Aplikasi: JWT pemilik. GraphiQL hanya di luar produksi (NFR-06).
graphql_router = GraphQLRouter(
    schema,
    context_getter=get_konteks,
    graphql_ide=None if settings.produksi else "graphiql",
    tags=["graphql"],
)
# Panel: X-Internal-Token; tanpa GraphiQL.
graphql_router_internal = GraphQLRouter(
    schema, context_getter=get_konteks_internal, graphql_ide=None, tags=["internal"]
)
