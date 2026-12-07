from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import User
from .security import JENIS_ACCESS, baca_token

# tokenUrl dipakai tombol "Authorize" di Swagger UI (/docs).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
# Sama, tetapi membalas None (bukan 401) bila header Authorization tidak ada.
oauth2_opsional = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def pastikan_aktif(user: User) -> User:
    """Akun yang dinonaktifkan admin ditolak walaupun tokennya masih sah."""
    if not user.aktif:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Akun dinonaktifkan oleh admin")
    return user


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    """Dependency: membaca header `Authorization: Bearer <token>`.

    Hanya access token yang diterima; refresh token ditolak dengan 401.
    """
    gagal = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Token tidak valid atau sudah kedaluwarsa",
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
    token: str | None = Depends(oauth2_opsional), db: Session = Depends(get_db)
) -> User | None:
    """Dipakai GraphQL: tanpa header Authorization hasilnya None, agar GraphiQL
    dan introspeksi schema tetap bisa dibuka. Bila token dikirim, aturannya sama
    dengan [get_current_user]: token rusak/kedaluwarsa tetap dibalas 401 sehingga
    klien Flutter tahu harus me-refresh token."""
    if token is None:
        return None
    return get_current_user(token, db)


# Alias agar parameter endpoint lebih ringkas:
#   def endpoint(db: DbSession, user: UserAktif): ...
DbSession = Annotated[Session, Depends(get_db)]
UserAktif = Annotated[User, Depends(get_current_user)]
