"""Schema GraphQL TabungKu: satu endpoint POST /graphql di samping REST.

Login, register, dan refresh token tetap lewat REST (/auth/...). GraphQL
memakai access token yang sama di header `Authorization: Bearer <token>`.
Coba di browser: http://localhost:8000/graphql (GraphiQL).
"""

from datetime import date
from typing import Annotated

import strawberry
from graphql import GraphQLError
from pydantic import ValidationError
from strawberry.extensions import MaskErrors, QueryDepthLimiter
from strawberry.fastapi import GraphQLRouter
from strawberry.schema.config import StrawberryConfig

from .. import schemas
from ..layanan import kegiatan as layanan_kegiatan
from ..layanan import laporan as layanan_laporan
from ..layanan.galat import InputTidakValid, TidakDitemukan
from .konteks import Info, butuh_login, get_konteks
from .types import (
    HalamanKegiatan,
    Kegiatan,
    KegiatanInput,
    KegiatanPatch,
    LaporanHarian,
    Pengguna,
    RingkasanHari,
    Tipe,
    Urutan,
)

MAKS_LIMIT = 200


def _validasi(data: KegiatanInput) -> schemas.KegiatanInput:
    """Aturan bisnis yang sama dengan REST (app/schemas.py) dicek di sini."""
    return schemas.KegiatanInput.model_validate(strawberry.asdict(data))


def _perubahan(data: KegiatanPatch) -> dict:
    """Field yang tidak dikirim (UNSET) atau bernilai null diabaikan."""
    return {
        k: v
        for k, v in strawberry.asdict(data).items()
        if v is not strawberry.UNSET and v is not None
    }


@strawberry.type
class Query:
    @strawberry.field(description="Profil pengguna yang login")
    def me(self, info: Info) -> Pengguna:
        _, user = butuh_login(info)
        return user

    @strawberry.field(description="Daftar kegiatan milik pengguna yang login")
    def kegiatan(
        self,
        info: Info,
        tanggal: date | None = None,
        tipe: Tipe | None = None,
        selesai: bool | None = None,
        q: Annotated[str | None, strawberry.argument(description="Cari di judul")] = None,
        urut: Urutan = schemas.Urutan.terbaru,
        limit: int = 50,
        offset: int = 0,
    ) -> HalamanKegiatan:
        _, user = butuh_login(info)
        if not 1 <= limit <= MAKS_LIMIT or offset < 0:
            raise InputTidakValid(f"limit harus 1-{MAKS_LIMIT} dan offset tidak boleh negatif")
        stmt = layanan_kegiatan.query_daftar(user, tanggal, tipe, selesai, q)
        return HalamanKegiatan(stmt=stmt, urut=urut, limit=limit, offset=offset)

    @strawberry.field(
        description="Satu kegiatan. null bila tidak ada atau milik pengguna lain."
    )
    def detail_kegiatan(self, info: Info, id: int) -> Kegiatan | None:
        db, user = butuh_login(info)
        try:
            return layanan_kegiatan.ambil_milik(db, id, user)
        except TidakDitemukan:
            return None

    @strawberry.field(description="Ringkasan satu hari dan pengeluaran per kategori")
    def laporan_harian(self, info: Info, tanggal: date) -> LaporanHarian:
        db, user = butuh_login(info)
        return layanan_laporan.harian(db, user, tanggal)

    @strawberry.field(
        description="Ringkasan setiap hari dari mulai sampai sampai (inklusif), maksimal 31 hari"
    )
    def laporan_rentang(self, info: Info, mulai: date, sampai: date) -> list[RingkasanHari]:
        db, user = butuh_login(info)
        return layanan_laporan.rentang(db, user, mulai, sampai)


@strawberry.type
class Mutation:
    @strawberry.mutation
    def tambah_kegiatan(self, info: Info, data: KegiatanInput) -> Kegiatan:
        db, user = butuh_login(info)
        return layanan_kegiatan.tambah(db, user, _validasi(data))

    @strawberry.mutation(description="Mengganti seluruh field kegiatan")
    def ganti_kegiatan(self, info: Info, id: int, data: KegiatanInput) -> Kegiatan:
        db, user = butuh_login(info)
        valid = _validasi(data)
        return layanan_kegiatan.ganti(db, layanan_kegiatan.ambil_milik(db, id, user), valid)

    @strawberry.mutation(description='Contoh: ubah_kegiatan(id: 1, data: {selesai: true})')
    def ubah_kegiatan(self, info: Info, id: int, data: KegiatanPatch) -> Kegiatan:
        db, user = butuh_login(info)
        k = layanan_kegiatan.ambil_milik(db, id, user)
        return layanan_kegiatan.ubah_sebagian(db, k, _perubahan(data))

    @strawberry.mutation(description="Mengembalikan true bila berhasil dihapus")
    def hapus_kegiatan(self, info: Info, id: int) -> bool:
        db, user = butuh_login(info)
        layanan_kegiatan.hapus(db, layanan_kegiatan.ambil_milik(db, id, user))
        return True


# Galat yang memang bagian dari alur normal (input salah, data tidak ada).
_GALAT_WAJAR = (GraphQLError, TidakDitemukan, InputTidakValid, ValidationError)


def _wajar(error: GraphQLError) -> bool:
    """original_error None berarti galat sintaks/validasi query dari GraphQL sendiri."""
    return error.original_error is None or isinstance(error.original_error, _GALAT_WAJAR)


class TerjemahkanGalat(MaskErrors):
    """Mengubah exception dari resolver menjadi galat GraphQL yang rapi.

    Setiap galat diberi `extensions.code` agar klien dapat membedakannya.
    Exception yang tidak dikenal (bug, database mati) disamarkan supaya detail
    internal server tidak bocor ke klien.
    """

    def __init__(self) -> None:
        super().__init__(error_message="Terjadi kesalahan di server")

    def anonymise_error(self, error: GraphQLError) -> GraphQLError:
        asli = error.original_error
        if asli is None or isinstance(asli, GraphQLError):
            # Galat sintaks/validasi query dari GraphQL sendiri, atau galat
            # yang sengaja dilempar resolver (misalnya UNAUTHENTICATED).
            return error
        if isinstance(asli, TidakDitemukan):
            return self._ganti(error, str(asli), {"code": "NOT_FOUND"})
        if isinstance(asli, InputTidakValid):
            return self._ganti(error, str(asli), {"code": "BAD_USER_INPUT"})
        if isinstance(asli, ValidationError):
            detail = asli.errors(include_url=False, include_context=False, include_input=False)
            pesan = "; ".join(e["msg"] for e in detail)
            return self._ganti(error, pesan, {"code": "BAD_USER_INPUT", "detail": detail})
        return self._ganti(error, self.error_message, {"code": "INTERNAL_SERVER_ERROR"})

    @staticmethod
    def _ganti(error: GraphQLError, pesan: str, extensions: dict) -> GraphQLError:
        return GraphQLError(
            pesan,
            nodes=error.nodes,
            source=error.source,
            positions=error.positions,
            path=error.path,
            extensions=extensions,
        )


class SchemaTabungKu(strawberry.Schema):
    def process_errors(self, errors, execution_context=None) -> None:
        """Hanya galat tak terduga yang dicatat ke log (lengkap dengan traceback).
        Bawaan Strawberry mencatat semuanya, termasuk "Kegiatan tidak ditemukan"."""
        super().process_errors([e for e in errors if not _wajar(e)], execution_context)


schema = SchemaTabungKu(
    query=Query,
    mutation=Mutation,
    # snake_case seperti REST, agar model Flutter cukup punya satu fromJson.
    config=StrawberryConfig(auto_camel_case=False),
    extensions=[
        TerjemahkanGalat,
        # Schema ini tidak rekursif, tetapi batas kedalaman tetap dipasang
        # sebagai pengaman bila nanti ada relasi bolak-balik.
        lambda: QueryDepthLimiter(max_depth=6),
    ],
)

graphql_router = GraphQLRouter(schema, context_getter=get_konteks, tags=["graphql"])
