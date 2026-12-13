"""US-01 (login, sesi, refresh token) dan US-02 KP 3, KP 6 (akun nonaktif, Argon2id)."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.config import settings
from app.models import Peran
from app.security import buat_access_token, cek_password, hash_password

from .conftest import PASSWORD, bearer, masuk

# Dibuat dengan PHP 8.5: password_hash("Kasir12345", PASSWORD_ARGON2ID,
# ["memory_cost" => 65536, "time_cost" => 4, "threads" => 1]), yaitu
# parameter bawaan driver argon2id Laravel.
HASH_DARI_PHP = (
    "$argon2id$v=19$m=65536,t=4,p=1$Yks+glJd0lvt5NY+cbJzeg$"
    "AzLywAYwEuJuYFUFEFENAc340108DqXhuSxt6fNnTtI"
)


def payload(token: str) -> dict:
    """Membaca payload seperti jwt.io (tanpa memeriksa tanda tangan)."""
    return jwt.decode(token, options={"verify_signature": False})


def refresh(client, token: str):
    return client.post("/auth/refresh", json={"refresh_token": token})


class TestHashPassword:
    def test_hash_argon2id(self):
        assert hash_password(PASSWORD).startswith("$argon2id$")

    def test_memverifikasi_hash_dari_php(self):
        assert cek_password("Kasir12345", HASH_DARI_PHP)
        assert not cek_password("kasir12345", HASH_DARI_PHP)

    @pytest.mark.parametrize(
        "hash_lain",
        ["", "$2y$12$abcdefghijklmnopqrstuuK1Yl8Tq2N8e0bJ4kxzZ5Xn5r0b8y6pK", "teks-biasa"],
    )
    def test_hash_bukan_argon2_dianggap_salah(self, hash_lain):
        assert cek_password(PASSWORD, hash_lain) is False


class TestLogin:
    @pytest.mark.parametrize("peran", [Peran.kasir, Peran.pemilik])
    def test_berhasil_dan_profil_memuat_peran(self, client, buat_user, peran):
        buat_user("budi@roti.test", peran)
        res = masuk(client, "budi@roti.test")
        assert res.status_code == 200
        token = res.json()
        assert token["token_type"] == "bearer"
        profil = client.get("/users/me", headers=bearer(token["access_token"])).json()
        assert profil == {"id": 1, "nama": "Budi", "email": "budi@roti.test", "peran": peran.value}
        assert "password_hash" not in profil

    def test_mencatat_login_terakhir(self, client, buat_user, buat_sesi):
        from app.models import User

        user = buat_user("budi@roti.test")
        assert user.login_terakhir is None
        token = masuk(client, "budi@roti.test").json()
        with buat_sesi() as db:
            pertama = db.get(User, user.id).login_terakhir
        assert pertama is not None
        # Refresh token bukan login, jadi tidak mengubah waktunya.
        refresh(client, token["refresh_token"])
        with buat_sesi() as db:
            assert db.get(User, user.id).login_terakhir == pertama

    def test_login_gagal_tidak_mencatat_login_terakhir(self, client, buat_user, buat_sesi):
        from app.models import User

        user = buat_user("budi@roti.test", aktif=False)
        masuk(client, "budi@roti.test")
        masuk(client, "budi@roti.test", "salah12345")
        with buat_sesi() as db:
            assert db.get(User, user.id).login_terakhir is None

    def test_akun_dari_panel_dengan_hash_php(self, client, buat_user):
        buat_user("sari@roti.test", password_hash=HASH_DARI_PHP)
        assert masuk(client, "sari@roti.test", "Kasir12345").status_code == 200

    def test_email_tidak_peka_huruf_besar_dan_spasi(self, client, buat_user):
        buat_user("budi@roti.test")
        assert masuk(client, "  Budi@Roti.TEST ").status_code == 200

    @pytest.mark.parametrize(
        ("email", "password"),
        [("budi@roti.test", "salah12345"), ("tidakada@roti.test", PASSWORD)],
    )
    def test_email_atau_password_salah_pesannya_sama(self, client, buat_user, email, password):
        buat_user("budi@roti.test")
        res = masuk(client, email, password)
        assert res.status_code == 401
        assert res.json() == {"detail": "Email atau password salah"}

    def test_akun_nonaktif_ditolak(self, client, buat_user):
        buat_user("budi@roti.test", aktif=False)
        res = masuk(client, "budi@roti.test")
        assert res.status_code == 403
        assert res.json() == {"detail": "Akun dinonaktifkan oleh admin"}

    def test_akun_sistem_tidak_bisa_login_walau_aktif(self, client, buat_user):
        buat_user("sistem@roti.test", Peran.sistem, aktif=True)
        res = masuk(client, "sistem@roti.test")
        assert res.status_code == 403

    def test_akun_nonaktif_dengan_password_salah_tidak_membocorkan_status(
        self, client, buat_user
    ):
        buat_user("budi@roti.test", aktif=False)
        assert masuk(client, "budi@roti.test", "salah12345").status_code == 401

    def test_tidak_ada_pendaftaran_mandiri(self, client):
        res = client.post(
            "/auth/register", json={"nama": "X", "email": "x@roti.test", "password": PASSWORD}
        )
        assert res.status_code == 404


class TestAksesDenganToken:
    def test_tanpa_token(self, client):
        res = client.get("/users/me")
        assert res.status_code == 401

    def test_token_palsu(self, client, kasir):
        token = jwt.encode(
            {"sub": "1", "jenis": "access", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
            "kunci-lain-yang-bukan-milik-server-ini-sama-sekali",
            algorithm="HS256",
        )
        assert client.get("/users/me", headers=bearer(token)).status_code == 401

    def test_access_token_kedaluwarsa(self, client, kasir, monkeypatch):
        monkeypatch.setattr(settings, "access_token_menit", -1)
        token = buat_access_token(kasir["user"].id)
        res = client.get("/users/me", headers=bearer(token))
        assert res.status_code == 401
        assert res.headers["www-authenticate"] == "Bearer"

    def test_akun_dinonaktifkan_setelah_login(self, client, kasir, ubah_user):
        ubah_user(kasir["user"].id, aktif=False)
        res = client.get("/users/me", headers=kasir["header"])
        assert res.status_code == 403
        assert res.json() == {"detail": "Akun dinonaktifkan oleh admin"}

    def test_akun_dihapus_setelah_login(self, client, kasir, buat_sesi):
        from app.models import User

        with buat_sesi() as db:
            db.delete(db.get(User, kasir["user"].id))
            db.commit()
        assert client.get("/users/me", headers=kasir["header"]).status_code == 401


class TestRefresh:
    def test_jenis_dan_umur_token(self, kasir):
        access = payload(kasir["access_token"])
        refresh_ = payload(kasir["refresh_token"])
        assert access["jenis"] == "access"
        assert refresh_["jenis"] == "refresh"
        assert access["sub"] == refresh_["sub"] == str(kasir["user"].id)
        assert access["exp"] - access["iat"] == settings.access_token_menit * 60
        assert refresh_["exp"] - refresh_["iat"] == settings.refresh_token_hari * 86400
        # Peran tidak ada di token; selalu dibaca dari database.
        assert "peran" not in access

    def test_membalas_pasangan_token_baru(self, client, kasir):
        res = refresh(client, kasir["refresh_token"])
        assert res.status_code == 200
        baru = res.json()
        assert baru["access_token"] != kasir["access_token"]
        assert baru["refresh_token"] != kasir["refresh_token"]
        profil = client.get("/users/me", headers=bearer(baru["access_token"]))
        assert profil.json()["email"] == "kasir@roti.test"

    def test_menolak_access_token(self, client, kasir):
        res = refresh(client, kasir["access_token"])
        assert res.status_code == 401
        assert res.json() == {"detail": "Refresh token tidak valid atau sudah kedaluwarsa"}

    def test_refresh_token_tidak_bisa_membuka_data(self, client, kasir):
        assert client.get("/users/me", headers=bearer(kasir["refresh_token"])).status_code == 401

    @pytest.mark.parametrize("token", ["", "abc.def.ghi", "bukan-jwt"])
    def test_menolak_token_rusak(self, client, token):
        assert refresh(client, token).status_code in (401, 422)

    def test_menolak_refresh_token_kedaluwarsa(self, client, buat_user, monkeypatch):
        buat_user("budi@roti.test")
        monkeypatch.setattr(settings, "refresh_token_hari", -1)
        token = masuk(client, "budi@roti.test").json()["refresh_token"]
        assert refresh(client, token).status_code == 401

    def test_akun_nonaktif_tidak_bisa_refresh(self, client, kasir, ubah_user):
        ubah_user(kasir["user"].id, aktif=False)
        res = refresh(client, kasir["refresh_token"])
        assert res.status_code == 403
        assert res.json() == {"detail": "Akun dinonaktifkan oleh admin"}
