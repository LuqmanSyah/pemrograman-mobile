from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from .config import settings

# Argon2: algoritma hash password yang direkomendasikan saat ini.
_hasher = PasswordHash.recommended()

# Nilai klaim "jenis" pada payload token.
JENIS_ACCESS = "access"
JENIS_REFRESH = "refresh"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def cek_password(password: str, hash_tersimpan: str) -> bool:
    return _hasher.verify(password, hash_tersimpan)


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
