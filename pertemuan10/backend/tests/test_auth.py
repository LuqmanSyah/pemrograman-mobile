"""Bagian A–E dan latihan 1–3: register, login, profil, ganti password."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import select

from app.config import settings
from app.models import User

from .conftest import PASSWORD, bearer, daftar, masuk


class TestRegister:
    def test_berhasil_tanpa_password_hash(self, client):
        res = daftar(client, "  Budi  ", "Budi@Contoh.ID")
        assert res.status_code == 201
        assert res.json() == {
            "id": 1,
            "nama": "Budi",  # spasi di tepi dibuang
            "email": "budi@contoh.id",  # disimpan huruf kecil
            "target_harian": 20000,
        }

    def test_email_sama_ditolak_409_tanpa_peduli_huruf_besar(self, client):
        daftar(client, "Budi", "budi@contoh.id")
        res = daftar(client, "Budi lagi", "BUDI@contoh.id")
        assert res.status_code == 409
        assert res.json() == {"detail": "Email sudah terdaftar"}

    @pytest.mark.parametrize(
        ("nama", "email", "password", "field"),
        [
            ("Budi", "bukan-email", PASSWORD, "email"),
            ("Budi", "budi@contoh.id", "123", "password"),
            ("Budi", "budi@contoh.id", "x" * 73, "password"),
            ("   ", "budi@contoh.id", PASSWORD, "nama"),
        ],
    )
    def test_data_tidak_valid_422(self, client, nama, email, password, field):
        res = daftar(client, nama, email, password)
        assert res.status_code == 422
        assert res.json()["detail"][0]["loc"] == ["body", field]

    @pytest.mark.parametrize("password", ["hanyahuruf", "12345678", "--------"])
    def test_latihan3_password_wajib_huruf_dan_angka(self, client, password):
        res = daftar(client, "Budi", "budi@contoh.id", password)
        assert res.status_code == 422
        assert "minimal satu huruf dan satu angka" in res.json()["detail"][0]["msg"]

    def test_password_disimpan_sebagai_hash_argon2id(self, client, buat_sesi):
        daftar(client, "Budi", "budi@contoh.id")
        with buat_sesi() as db:
            hash_tersimpan = db.scalar(select(User.password_hash))
        assert hash_tersimpan.startswith("$argon2id$")
        assert PASSWORD not in hash_tersimpan


class TestLogin:
    def test_berhasil_membalas_access_dan_refresh_token(self, client):
        daftar(client, "Budi", "budi@contoh.id")
        res = masuk(client, "  BUDI@contoh.id ")
        assert res.status_code == 200
        body = res.json()
        assert body["token_type"] == "bearer"
        assert body["access_token"] and body["refresh_token"]

    def test_pesan_sama_untuk_email_salah_dan_password_salah(self, client):
        daftar(client, "Budi", "budi@contoh.id")
        salah_password = masuk(client, "budi@contoh.id", "salah12345")
        salah_email = masuk(client, "siapa@contoh.id")
        assert salah_password.status_code == salah_email.status_code == 401
        assert salah_password.json() == salah_email.json() == {
            "detail": "Email atau password salah"
        }

    def test_login_memakai_form_bukan_json(self, client):
        daftar(client, "Budi", "budi@contoh.id")
        res = client.post(
            "/auth/login", json={"username": "budi@contoh.id", "password": PASSWORD}
        )
        assert res.status_code == 422


class TestProfil:
    def test_tanpa_token_401(self, client):
        res = client.get("/users/me")
        assert res.status_code == 401
        assert res.json() == {"detail": "Not authenticated"}
        assert res.headers["www-authenticate"] == "Bearer"

    def test_dengan_token(self, client, budi):
        res = client.get("/users/me", headers=budi["header"])
        assert res.status_code == 200
        assert res.json()["email"] == "budi@contoh.id"
        assert "password_hash" not in res.json()

    def test_token_diubah_satu_huruf_401(self, client, budi):
        header, payload, tanda_tangan = budi["access_token"].split(".")
        i = len(payload) // 2
        palsu = payload[:i] + ("A" if payload[i] != "A" else "B") + payload[i + 1 :]
        res = client.get("/users/me", headers=bearer(f"{header}.{palsu}.{tanda_tangan}"))
        assert res.status_code == 401
        assert res.json() == {"detail": "Token tidak valid atau sudah kedaluwarsa"}

    def test_token_ditandatangani_kunci_lain_401(self, client, budi):
        sekarang = datetime.now(timezone.utc)
        palsu = jwt.encode(
            {"sub": "1", "jenis": "access", "exp": sekarang + timedelta(minutes=5)},
            "kunci-penyerang-yang-tidak-tahu-rahasia-server",
            algorithm="HS256",
        )
        assert client.get("/users/me", headers=bearer(palsu)).status_code == 401

    def test_latihan2_token_kedaluwarsa_401(self, client, budi, monkeypatch):
        # Setara ACCESS_TOKEN_MENIT=1 lalu menunggu: token dibuat sudah lewat exp.
        monkeypatch.setattr(settings, "access_token_menit", -1)
        token = masuk(client, "budi@contoh.id").json()["access_token"]
        res = client.get("/users/me", headers=bearer(token))
        assert res.status_code == 401
        assert res.json() == {"detail": "Token tidak valid atau sudah kedaluwarsa"}

    def test_akun_nonaktif_403(self, client, budi, buat_sesi):
        with buat_sesi() as db:
            db.scalar(select(User)).aktif = False
            db.commit()
        assert client.get("/users/me", headers=budi["header"]).status_code == 403
        res = masuk(client, "budi@contoh.id")
        assert res.status_code == 403
        assert res.json() == {"detail": "Akun dinonaktifkan oleh admin"}


class TestGantiPassword:
    """Latihan 1: POST /auth/ganti-password."""

    URL = "/auth/ganti-password"

    def test_berhasil(self, client, budi):
        res = client.post(
            self.URL,
            headers=budi["header"],
            json={"password_lama": PASSWORD, "password_baru": "rahasiaBaru456"},
        )
        assert res.status_code == 204
        assert masuk(client, "budi@contoh.id").status_code == 401
        assert masuk(client, "budi@contoh.id", "rahasiaBaru456").status_code == 200

    def test_wajib_login(self, client, budi):
        res = client.post(
            self.URL, json={"password_lama": PASSWORD, "password_baru": "rahasiaBaru456"}
        )
        assert res.status_code == 401

    def test_password_lama_salah_400(self, client, budi):
        res = client.post(
            self.URL,
            headers=budi["header"],
            json={"password_lama": "salah12345", "password_baru": "rahasiaBaru456"},
        )
        assert res.status_code == 400
        assert res.json() == {"detail": "Password lama salah"}
        assert masuk(client, "budi@contoh.id").status_code == 200  # tidak berubah

    @pytest.mark.parametrize(
        ("baru", "pesan"),
        [
            (PASSWORD, "harus berbeda"),
            ("hanyahuruf", "minimal satu huruf dan satu angka"),
            ("ab1", "at least 8 characters"),
        ],
    )
    def test_password_baru_tidak_valid_422(self, client, budi, baru, pesan):
        res = client.post(
            self.URL,
            headers=budi["header"],
            json={"password_lama": PASSWORD, "password_baru": baru},
        )
        assert res.status_code == 422
        assert pesan in res.json()["detail"][0]["msg"]
