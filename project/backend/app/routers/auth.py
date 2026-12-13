from datetime import datetime
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from ..deps import PESAN_AKUN_NONAKTIF, DbSession, UserAktif, pastikan_aktif
from ..models import User
from ..schemas import RefreshInput, Token, UserOut
from ..security import (
    JENIS_REFRESH,
    baca_token,
    buat_access_token,
    buat_refresh_token,
    cek_password,
    cek_password_pengalih,
)

# Tidak ada endpoint pendaftaran: akun kasir/pemilik dibuat admin dari panel
# (US-01 KP 5, US-02).
router = APIRouter(tags=["auth"])

_RESPON_401 = {401: {"description": "Belum login atau token tidak valid"}}
_RESPON_403 = {403: {"description": PESAN_AKUN_NONAKTIF}}


def _pasangan_token(user: User) -> Token:
    return Token(
        access_token=buat_access_token(user.id),
        refresh_token=buat_refresh_token(user.id),
    )


@router.post("/auth/login", response_model=Token, responses={**_RESPON_401, **_RESPON_403})
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Login memakai form `username` (berisi email) dan `password` (US-01).

    Membalas `access_token` (umur pendek, untuk header `Authorization`) dan
    `refresh_token` (umur panjang, hanya untuk `POST /auth/refresh`).
    Batas 5 percobaan per menit per IP dipasang di Nginx (NFR-06).
    """
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    if user is None:
        cek_password_pengalih(form.password)
    # Pesan sengaja sama untuk email salah maupun password salah (US-01 KP 2).
    if user is None or not cek_password(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau password salah")
    # Status aktif baru diperiksa setelah password benar, agar pesan "nonaktif"
    # tidak membocorkan email yang terdaftar (US-01 KP 3).
    pastikan_aktif(user)
    # Waktu WIB (zona waktu container), ditampilkan di panel. Refresh token
    # tidak mengubahnya: yang dicatat hanya login dengan password.
    user.login_terakhir = datetime.now()
    db.commit()
    return _pasangan_token(user)


@router.post("/auth/refresh", response_model=Token, responses={**_RESPON_401, **_RESPON_403})
def refresh(data: RefreshInput, db: DbSession):
    """Tukar refresh token dengan pasangan token baru (US-01 KP 4).

    Ditolak (401) bila yang dikirim access token, token rusak/palsu, sudah
    kedaluwarsa, atau akunnya sudah dihapus. Akun nonaktif ditolak dengan 403.
    """
    gagal = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Refresh token tidak valid atau sudah kedaluwarsa"
    )
    try:
        user_id = baca_token(data.refresh_token, JENIS_REFRESH)
    except jwt.InvalidTokenError:
        raise gagal from None
    user = db.get(User, user_id)
    if user is None:
        raise gagal
    pastikan_aktif(user)
    return _pasangan_token(user)


@router.get("/users/me", response_model=UserOut, responses={**_RESPON_401, **_RESPON_403})
def profil_saya(user: UserAktif):
    """Profil pengguna yang login, termasuk perannya (kasir atau pemilik)."""
    return user
