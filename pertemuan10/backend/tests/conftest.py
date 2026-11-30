"""Fixture bersama.

Tes memakai SQLite di memori (bukan MySQL) agar cepat dan tidak menyentuh
data di container. Dependency `get_db` diganti lewat `dependency_overrides`,
sehingga kode endpoint yang diuji sama persis dengan yang berjalan di server.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import models  # noqa: F401  (mendaftarkan tabel ke Base.metadata)
from app.database import Base, get_db
from app.main import app

PASSWORD = "rahasia123"


@pytest.fixture
def buat_sesi():
    """Pabrik session ke database SQLite baru untuk setiap tes."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        # Satu koneksi bersama: database di memori hilang bila koneksinya ditutup.
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def client(buat_sesi):
    def get_db_uji():
        db = buat_sesi()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = get_db_uji
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def daftar(client, nama: str, email: str, password: str = PASSWORD):
    return client.post(
        "/auth/register", json={"nama": nama, "email": email, "password": password}
    )


def masuk(client, email: str, password: str = PASSWORD):
    # Form, bukan JSON (standar OAuth2 password flow).
    return client.post("/auth/login", data={"username": email, "password": password})


def akun(client, nama: str, email: str) -> dict:
    """Mendaftar lalu login. Mengembalikan token dan header Authorization."""
    assert daftar(client, nama, email).status_code == 201
    token = masuk(client, email).json()
    return {**token, "header": bearer(token["access_token"])}


@pytest.fixture
def budi(client):
    return akun(client, "Budi", "budi@contoh.id")


@pytest.fixture
def ani(client):
    return akun(client, "Ani", "ani@contoh.id")
