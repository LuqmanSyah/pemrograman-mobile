from datetime import date

from fastapi import APIRouter, Query, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from ..deps import DbSession, UserAktif
from ..layanan import kegiatan as layanan
from ..models import Tipe
from ..schemas import KegiatanInput, KegiatanOut, KegiatanPatch, Urutan

router = APIRouter(prefix="/kegiatan", tags=["kegiatan"])

# Logika dan query ada di app/layanan/kegiatan.py (dipakai juga oleh GraphQL).
# `TidakDitemukan` dari layanan diubah menjadi 404 oleh handler di main.py.
_RESPON_404 = {404: {"description": "Kegiatan tidak ditemukan (atau milik pengguna lain)"}}


@router.get("", response_model=list[KegiatanOut])
def daftar_kegiatan(
    response: Response,
    # Parameter tanpa nilai bawaan harus ditulis sebelum yang ber-default.
    db: DbSession,
    user: UserAktif,
    tanggal: date | None = None,
    tipe: Tipe | None = None,
    selesai: bool | None = Query(None, description="true: hanya yang selesai, false: yang belum"),
    q: str | None = Query(None, description="Cari di judul"),
    urut: Urutan = Query(
        Urutan.terbaru,
        description="terbaru: tanggal dan id terbesar dulu; terlama: kebalikannya. "
        "Kegiatan yang belum selesai tetap ditampilkan lebih dulu.",
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Daftar kegiatan milik pengguna yang login. Header `X-Total-Count` berisi
    jumlah seluruh data yang cocok dengan filter (sebelum `limit`/`offset`)."""
    stmt = layanan.query_daftar(user, tanggal, tipe, selesai, q)
    response.headers["X-Total-Count"] = str(layanan.hitung(db, stmt))
    return layanan.ambil_halaman(db, stmt, urut, limit, offset)


@router.get("/{kegiatan_id}", response_model=KegiatanOut, responses=_RESPON_404)
def detail_kegiatan(kegiatan_id: int, db: DbSession, user: UserAktif):
    return layanan.ambil_milik(db, kegiatan_id, user)


@router.post("", response_model=KegiatanOut, status_code=status.HTTP_201_CREATED)
def tambah_kegiatan(data: KegiatanInput, db: DbSession, user: UserAktif):
    return layanan.tambah(db, user, data)


@router.put("/{kegiatan_id}", response_model=KegiatanOut, responses=_RESPON_404)
def ganti_kegiatan(kegiatan_id: int, data: KegiatanInput, db: DbSession, user: UserAktif):
    """Mengganti seluruh field kegiatan."""
    return layanan.ganti(db, layanan.ambil_milik(db, kegiatan_id, user), data)


@router.patch("/{kegiatan_id}", response_model=KegiatanOut, responses=_RESPON_404)
def ubah_sebagian(kegiatan_id: int, data: KegiatanPatch, db: DbSession, user: UserAktif):
    """Contoh: {"selesai": true} untuk mencentang kegiatan."""
    k = layanan.ambil_milik(db, kegiatan_id, user)
    try:
        return layanan.ubah_sebagian(db, k, data.model_dump(exclude_unset=True))
    except ValidationError as e:
        # Dibalas 422 dengan format yang sama seperti validasi bawaan FastAPI.
        raise RequestValidationError(e.errors(include_url=False, include_context=False)) from e


@router.delete(
    "/{kegiatan_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_RESPON_404
)
def hapus_kegiatan(kegiatan_id: int, db: DbSession, user: UserAktif):
    layanan.hapus(db, layanan.ambil_milik(db, kegiatan_id, user))
