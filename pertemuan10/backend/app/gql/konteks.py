"""Konteks per request GraphQL: session database dan pengguna yang login."""

from typing import Annotated

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy.orm import Session
from strawberry.fastapi import BaseContext

from ..deps import DbSession, get_user_opsional
from ..models import User


class Konteks(BaseContext):
    def __init__(self, db: Session, user: User | None) -> None:
        super().__init__()
        self.db = db
        self.user = user


def get_konteks(
    db: DbSession, user: Annotated[User | None, Depends(get_user_opsional)]
) -> Konteks:
    """Dependency FastAPI biasa, jadi `get_db` (dan override-nya di tes) ikut berlaku.

    Token yang dikirim tetapi tidak sah dibalas HTTP 401 di sini, sebelum query
    dijalankan. Tanpa token, `user` bernilai None dan resolver yang butuh login
    membalas galat UNAUTHENTICATED (lihat [butuh_login]).
    """
    return Konteks(db, user)


Info = strawberry.Info[Konteks, None]


def butuh_login(info: Info) -> tuple[Session, User]:
    """Dipanggil di awal setiap resolver data. Mengembalikan (db, user)."""
    user = info.context.user
    if user is None:
        raise GraphQLError(
            "Belum login: kirim header Authorization: Bearer <access_token>",
            extensions={"code": "UNAUTHENTICATED"},
        )
    return info.context.db, user
