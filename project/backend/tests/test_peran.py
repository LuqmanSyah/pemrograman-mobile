"""Pemeriksaan peran (NFR-04): endpoint khusus pemilik menolak kasir dengan 403."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.database import get_db
from app.deps import UserAktif, UserPemilik

from .conftest import bearer


@pytest.fixture
def client_peran(get_db_uji):
    """App kecil berisi endpoint contoh untuk setiap tingkat akses."""
    app_uji = FastAPI()

    @app_uji.get("/semua")
    def semua(user: UserAktif):
        return {"peran": user.peran}

    @app_uji.get("/khusus-pemilik")
    def khusus_pemilik(user: UserPemilik):
        return {"peran": user.peran}

    app_uji.dependency_overrides[get_db] = get_db_uji
    with TestClient(app_uji) as c:
        yield c


def test_kasir_dan_pemilik_boleh_ke_endpoint_umum(client_peran, kasir, pemilik):
    assert client_peran.get("/semua", headers=kasir["header"]).json() == {"peran": "kasir"}
    assert client_peran.get("/semua", headers=pemilik["header"]).json() == {"peran": "pemilik"}


def test_pemilik_boleh_ke_endpoint_pemilik(client_peran, pemilik):
    res = client_peran.get("/khusus-pemilik", headers=pemilik["header"])
    assert res.status_code == 200


def test_kasir_ditolak_dari_endpoint_pemilik(client_peran, kasir):
    res = client_peran.get("/khusus-pemilik", headers=kasir["header"])
    assert res.status_code == 403
    assert res.json() == {"detail": "Akses hanya untuk peran: pemilik"}


def test_perubahan_peran_dari_panel_langsung_berlaku(client_peran, kasir, ubah_user):
    from app.models import Peran

    # Token lama tetap dipakai; peran dibaca ulang dari database.
    ubah_user(kasir["user"].id, peran=Peran.pemilik)
    res = client_peran.get("/khusus-pemilik", headers=kasir["header"])
    assert res.status_code == 200


def test_tanpa_token_ditolak(client_peran):
    assert client_peran.get("/khusus-pemilik", headers=bearer("x")).status_code == 401
    assert client_peran.get("/khusus-pemilik").status_code == 401
