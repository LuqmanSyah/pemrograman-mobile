from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from ..deps import DbSession, UserAktif, pastikan_aktif
from ..models import User
from ..schemas import GantiPassword, RefreshInput, Token, UserCreate, UserOut
from ..security import (
    JENIS_REFRESH,
    baca_token,
    buat_access_token,
    buat_refresh_token,
    cek_password,
    hash_password,
)

router = APIRouter(tags=["auth"])

_RESPON_401 = {401: {"description": "Belum login atau token tidak valid"}}
_RESPON_403 = {403: {"description": "Akun dinonaktifkan oleh admin"}}


def _pasangan_token(user: User) -> Token:
    return Token(
        access_token=buat_access_token(user.id),
        refresh_token=buat_refresh_token(user.id),
    )


@router.post(
    "/auth/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses={409: {"description": "Email sudah terdaftar"}},
)
def register(data: UserCreate, db: DbSession):
    email = data.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email sudah terdaftar")
    user = User(nama=data.nama, email=email, password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post(
    "/auth/login",
    response_model=Token,
    responses={**_RESPON_401, **_RESPON_403},
)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Login memakai form `username` (berisi email) dan `password`.

    Membalas `access_token` (umur pendek, untuk header `Authorization`) dan
    `refresh_token` (umur panjang, hanya untuk `POST /auth/refresh`).
    """
    user = db.scalar(select(User).where(User.email == form.username.strip().lower()))
    # Pesan sengaja sama untuk email salah maupun password salah.
    if user is None or not cek_password(form.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email atau password salah")
    pastikan_aktif(user)
    return _pasangan_token(user)


@router.post("/auth/refresh", response_model=Token, responses={**_RESPON_401, **_RESPON_403})
def refresh(data: RefreshInput, db: DbSession):
    """Tukar refresh token dengan pasangan token baru.

    Ditolak (401) bila yang dikirim access token, token rusak/palsu, atau
    sudah kedaluwarsa. Akun nonaktif ditolak dengan 403.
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
    return user


@router.post(
    "/auth/ganti-password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={400: {"description": "Password lama salah"}, **_RESPON_401},
)
def ganti_password(data: GantiPassword, db: DbSession, user: UserAktif):
    """Latihan 1: mengganti password pengguna yang sedang login.

    Password lama yang salah dibalas 400, bukan 401, karena tokennya sah;
    401 dipakai klien sebagai tanda untuk me-refresh token.
    """
    if not cek_password(data.password_lama, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Password lama salah")
    user.password_hash = hash_password(data.password_baru)
    db.commit()
