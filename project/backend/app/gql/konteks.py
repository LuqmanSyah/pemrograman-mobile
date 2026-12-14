"""Konteks per request GraphQL: session basis data, pengguna yang login, dan
waktu sekarang (pola pertemuan10/backend/app/gql/konteks.py).

Ada dua pintu ke skema yang sama:

- `/graphql` untuk aplikasi, dengan access token JWT (peran pemilik);
- `/internal/graphql` untuk panel, dengan `X-Internal-Token`. Panel memakai
  kueri dan resolver yang sama dengan aplikasi, sehingga dashboard, prediksi,
  dan rekomendasi di kedua tempat selalu sama (UAT-14).
"""

from datetime import datetime
from typing import Annotated

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy.orm import Session
from strawberry.fastapi import BaseContext

from ..deps import DbSession, Sekarang, TokenInternal, get_user_opsional
from ..models import Peran, User


class Konteks(BaseContext):
    def __init__(self, db: Session, user: User | None, sekarang: datetime, internal: bool = False) -> None:
        super().__init__()
        self.db = db
        self.user = user
        self.sekarang = sekarang
        self.internal = internal


def get_konteks(
    db: DbSession, sekarang: Sekarang, user: Annotated[User | None, Depends(get_user_opsional)]
) -> Konteks:
    """Dependency FastAPI biasa, jadi `get_db` (dan override-nya di tes) ikut
    berlaku. Token yang dikirim tetapi tidak sah dibalas HTTP 401 di sini."""
    return Konteks(db, user, sekarang)


def get_konteks_internal(db: DbSession, sekarang: Sekarang, _: None = TokenInternal) -> Konteks:
    """Panel admin: token internal sudah diperiksa dependency (403 bila salah)."""
    return Konteks(db, None, sekarang, internal=True)


Info = strawberry.Info[Konteks, None]


def butuh_pemilik(info: Info) -> Session:
    """Dipanggil di awal setiap resolver. Semua kueri khusus pemilik (PRD 8.2),
    atau panel lewat pintu internal. Mengembalikan session basis data."""
    k = info.context
    if k.internal:
        return k.db
    if k.user is None:
        raise GraphQLError(
            "Belum login: kirim header Authorization: Bearer <access_token>",
            extensions={"code": "UNAUTHENTICATED"},
        )
    if k.user.peran != Peran.pemilik:
        raise GraphQLError("Akses hanya untuk peran: pemilik", extensions={"code": "FORBIDDEN"})
    return k.db
