import hmac
from collections.abc import Callable
from datetime import datetime
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import settings
from .database import get_db
from .models import Peran, User
from .security import JENIS_ACCESS, baca_token

# tokenUrl dipakai tombol "Authorize" di Swagger UI (/docs).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
# Untuk GraphQL: tanpa header pun tidak langsung 401, agar GraphiQL terbuka.
oauth2_opsional = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)

# Pesan galat dipakai aplikasi untuk membedakan 403 akun nonaktif (keluar dan
# kembali ke Login) dari 403 karena peran (cukup tampilkan pesan).
PESAN_TOKEN_TIDAK_VALID = "Token tidak valid atau sudah kedaluwarsa"
PESAN_AKUN_NONAKTIF = "Akun dinonaktifkan oleh admin"


def pastikan_aktif(user: User) -> User:
    """Akun yang dinonaktifkan admin ditolak walaupun tokennya masih sah (US-02 KP 3).
    Akun sistem (Data Historis) selalu dianggap nonaktif."""
    if not user.aktif or user.peran == Peran.sistem:
        raise HTTPException(status.HTTP_403_FORBIDDEN, PESAN_AKUN_NONAKTIF)
    return user


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Dependency: membaca header `Authorization: Bearer <token>`.

    Hanya access token yang diterima; refresh token ditolak dengan 401.
    """
    gagal = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        PESAN_TOKEN_TIDAK_VALID,
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        user_id = baca_token(token, JENIS_ACCESS)
    except jwt.InvalidTokenError:
        raise gagal from None
    user = db.get(User, user_id)
    if user is None:
        raise gagal
    return pastikan_aktif(user)


def get_user_opsional(
    token: Annotated[str | None, Depends(oauth2_opsional)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Dipakai GraphQL (pola pertemuan 10): tanpa header Authorization hasilnya
    None, sehingga GraphiQL dan introspeksi skema tetap bisa dibuka. Bila token
    dikirim, aturannya sama dengan [get_current_user]: token rusak atau
    kedaluwarsa dibalas HTTP 401 agar aplikasi me-refresh token."""
    if token is None:
        return None
    return get_current_user(token, db)


def get_sekarang() -> datetime:
    """Waktu WIB saat ini. Dependency tersendiri agar tes bisa memakai jam
    tetap (dashboard "hari ini", risiko habis per jam)."""
    return datetime.now().replace(microsecond=0)


def cek_token_internal(
    x_internal_token: Annotated[str | None, Header(alias="X-Internal-Token")] = None,
) -> None:
    """Endpoint /internal/* hanya untuk panel (DESAIN-TEKNIS 4.4). Token
    dibandingkan dengan waktu konstan. INTERNAL_TOKEN kosong berarti semua
    permintaan ditolak."""
    benar = settings.internal_token
    if not benar or not x_internal_token or not hmac.compare_digest(
        x_internal_token.encode(), benar.encode()
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Token internal tidak valid")


def butuh_peran(*peran: Peran) -> Callable[[User], User]:
    """Membuat dependency yang hanya meloloskan pengguna dengan salah satu [peran].

    Contoh: `user: Annotated[User, Depends(butuh_peran(Peran.pemilik))]`.
    """
    nama = ", ".join(p.value for p in peran)

    def cek(user: Annotated[User, Depends(get_current_user)]) -> User:
        if user.peran not in peran:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Akses hanya untuk peran: {nama}")
        return user

    return cek


# Alias agar parameter endpoint lebih ringkas:
#   def endpoint(db: DbSession, user: UserAktif): ...
DbSession = Annotated[Session, Depends(get_db)]
# Kasir dan pemilik (semua akun aplikasi yang aktif).
UserAktif = Annotated[User, Depends(get_current_user)]
# Khusus pemilik: dashboard, laporan, prediksi (PRD 8.2).
UserPemilik = Annotated[User, Depends(butuh_peran(Peran.pemilik))]
Sekarang = Annotated[datetime, Depends(get_sekarang)]
TokenInternal = Depends(cek_token_internal)
