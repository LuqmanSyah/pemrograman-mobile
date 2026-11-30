"""Tugas: access token 15 menit, refresh token 7 hari, POST /auth/refresh."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import delete, select

from app.config import settings
from app.models import User
from app.security import buat_access_token

from .conftest import bearer, masuk


def payload(token: str) -> dict:
    """Membaca payload seperti jwt.io (tanpa memeriksa tanda tangan)."""
    return jwt.decode(token, options={"verify_signature": False})


def refresh(client, token: str):
    return client.post("/auth/refresh", json={"refresh_token": token})


class TestIsiToken:
    def test_jenis_dan_umur_token(self, client, budi):
        access = payload(budi["access_token"])
        refresh_ = payload(budi["refresh_token"])
        assert access["jenis"] == "access"
        assert refresh_["jenis"] == "refresh"
        assert access["sub"] == refresh_["sub"] == "1"
        assert access["exp"] - access["iat"] == settings.access_token_menit * 60
        assert refresh_["exp"] - refresh_["iat"] == settings.refresh_token_hari * 86400

    def test_bawaan_15_menit_dan_7_hari(self):
        # Nilai bawaan Settings; di container diatur lewat .env.
        assert type(settings).model_fields["access_token_menit"].default == 15
        assert type(settings).model_fields["refresh_token_hari"].default == 7


class TestRefresh:
    def test_membalas_pasangan_token_baru(self, client, budi):
        res = refresh(client, budi["refresh_token"])
        assert res.status_code == 200
        baru = res.json()
        assert baru["token_type"] == "bearer"
        assert baru["access_token"] != budi["access_token"]
        assert baru["refresh_token"] != budi["refresh_token"]
        profil = client.get("/users/me", headers=bearer(baru["access_token"]))
        assert profil.json()["email"] == "budi@contoh.id"

    def test_menolak_access_token(self, client, budi):
        res = refresh(client, budi["access_token"])
        assert res.status_code == 401
        assert res.json() == {"detail": "Refresh token tidak valid atau sudah kedaluwarsa"}

    def test_get_current_user_menolak_refresh_token(self, client, budi):
        res = client.get("/users/me", headers=bearer(budi["refresh_token"]))
        assert res.status_code == 401
        # Refresh token juga tidak bisa dipakai membuka data.
        assert client.get("/kegiatan", headers=bearer(budi["refresh_token"])).status_code == 401

    @pytest.mark.parametrize("token", ["", "abc.def.ghi", "bukan-jwt"])
    def test_menolak_token_rusak(self, client, budi, token):
        assert refresh(client, token).status_code in (401, 422)

    def test_menolak_refresh_token_kedaluwarsa(self, client, budi, monkeypatch):
        monkeypatch.setattr(settings, "refresh_token_hari", -1)
        token = masuk(client, "budi@contoh.id").json()["refresh_token"]
        assert refresh(client, token).status_code == 401

    def test_menolak_token_tanpa_klaim_jenis(self, client, budi):
        # Format token praktikum bagian C (sebelum tugas): tidak ada "jenis".
        sekarang = datetime.now(timezone.utc)
        lama = jwt.encode(
            {"sub": "1", "iat": sekarang, "exp": sekarang + timedelta(minutes=5)},
            settings.jwt_secret,
            algorithm=settings.jwt_algoritma,
        )
        assert refresh(client, lama).status_code == 401
        assert client.get("/users/me", headers=bearer(lama)).status_code == 401

    def test_menolak_akun_nonaktif_403(self, client, budi, buat_sesi):
        with buat_sesi() as db:
            db.scalar(select(User)).aktif = False
            db.commit()
        res = refresh(client, budi["refresh_token"])
        assert res.status_code == 403
        assert res.json() == {"detail": "Akun dinonaktifkan oleh admin"}

    def test_menolak_pengguna_yang_sudah_dihapus(self, client, budi, buat_sesi):
        with buat_sesi() as db:
            db.execute(delete(User))
            db.commit()
        assert refresh(client, budi["refresh_token"]).status_code == 401


def test_access_token_dibuat_dengan_jti_unik():
    # Dua token pada detik yang sama tetap berbeda (dibutuhkan agar refresh
    # benar-benar menghasilkan token baru).
    assert buat_access_token(1) != buat_access_token(1)
