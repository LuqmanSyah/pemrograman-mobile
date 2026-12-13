"""Hash password dan JWT (PRD 4.1, NFR-04).

Refresh token bersifat stateless (tidak disimpan di database), sama seperti
pertemuan 10. Akun yang dinonaktifkan tetap tidak bisa memakai token lamanya,
karena setiap request dan setiap refresh memeriksa kolom `users.aktif`.
"""

import logging
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher

from .config import settings

log = logging.getLogger(__name__)

# Argon2id. Hash dari panel Laravel (password_hash PHP dengan PASSWORD_ARGON2ID)
# memakai format yang sama ($argon2id$v=19$m=...,t=...,p=...$...), sehingga
# dapat diverifikasi di sini walaupun parameter biayanya berbeda.
_hasher = PasswordHash((Argon2Hasher(),))

# Dipakai saat email tidak ditemukan, agar waktu respons login sama dengan
# saat password salah dan tidak membocorkan email mana yang terdaftar.
_HASH_PENGALIH = _hasher.hash("pengalih-waktu-login")

# Nilai klaim "jenis" pada payload token.
JENIS_ACCESS = "access"
JENIS_REFRESH = "refresh"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def cek_password(password: str, hash_tersimpan: str | None) -> bool:
    """True bila password cocok. Hash kosong atau bukan Argon2 dianggap salah."""
    if not hash_tersimpan:
        _hasher.verify(password, _HASH_PENGALIH)
        return False
    try:
        return _hasher.verify(password, hash_tersimpan)
    except UnknownHashError:
        # Biasanya tanda panel belum memakai driver hash argon2id.
        log.warning("Hash password bukan Argon2; periksa HASH_DRIVER panel admin")
        return False


def cek_password_pengalih(password: str) -> None:
    """Verifikasi tiruan untuk email yang tidak terdaftar (lihat _HASH_PENGALIH)."""
    _hasher.verify(password, _HASH_PENGALIH)


def _buat_token(user_id: int, jenis: str, umur: timedelta) -> str:
    sekarang = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),  # subject: pemilik token
        "jenis": jenis,  # access atau refresh
        "iat": sekarang,  # issued at
        "exp": sekarang + umur,
        # jwt id: membuat setiap token unik walaupun dibuat pada detik yang
        # sama, sehingga refresh selalu menghasilkan pasangan token baru.
        "jti": uuid4().hex,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algoritma)


def buat_access_token(user_id: int) -> str:
    return _buat_token(user_id, JENIS_ACCESS, timedelta(minutes=settings.access_token_menit))


def buat_refresh_token(user_id: int) -> str:
    return _buat_token(user_id, JENIS_REFRESH, timedelta(days=settings.refresh_token_hari))


def baca_token(token: str, jenis: str = JENIS_ACCESS) -> int:
    """Mengembalikan id pengguna (`sub`) dari token berjenis [jenis].

    Melempar `jwt.InvalidTokenError` bila token rusak, palsu, kedaluwarsa,
    tidak memuat klaim wajib, atau jenisnya berbeda (misalnya refresh token
    dipakai sebagai access token).

    Peran sengaja tidak disimpan di token: peran dan status aktif selalu dibaca
    dari database, sehingga perubahan dari panel langsung berlaku.
    """
    payload = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algoritma],
        options={"require": ["sub", "exp", "jenis"]},
    )
    if payload["jenis"] != jenis:
        raise jwt.InvalidTokenError(f"Token bukan {jenis} token")
    try:
        return int(payload["sub"])
    except ValueError as e:
        raise jwt.InvalidTokenError("Klaim sub bukan id pengguna") from e
