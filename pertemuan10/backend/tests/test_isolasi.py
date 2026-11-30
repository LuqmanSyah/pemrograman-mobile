"""Bagian F dan bukti isolasi data: Ani tidak dapat membaca, mengubah,
maupun menghapus kegiatan Budi."""

import pytest

KEGIATAN_BUDI = {
    "judul": "Makan siang",
    "tanggal": "2026-10-06",
    "selesai": True,
    "tipe": "pengeluaran",
    "nominal": 15000,
    "kategori": "Makan",
}


@pytest.fixture
def id_budi(client, budi) -> int:
    res = client.post("/kegiatan", headers=budi["header"], json=KEGIATAN_BUDI)
    assert res.status_code == 201
    return res.json()["id"]


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("GET", "/kegiatan"),
        ("GET", "/kegiatan/1"),
        ("POST", "/kegiatan"),
        ("PUT", "/kegiatan/1"),
        ("PATCH", "/kegiatan/1"),
        ("DELETE", "/kegiatan/1"),
        ("GET", "/laporan/harian?tanggal=2026-10-06"),
        ("GET", "/laporan/rentang?mulai=2026-10-01&sampai=2026-10-07"),
    ],
)
def test_semua_endpoint_data_wajib_login(client, method, url):
    res = client.request(method, url, json=KEGIATAN_BUDI)
    assert res.status_code == 401


def test_health_tetap_publik(client):
    # /health tidak memakai get_db yang di-override, jadi cukup memastikan
    # endpoint tidak meminta token (bukan 401).
    assert client.get("/health").status_code != 401


class TestIsolasi:
    def test_daftar_hanya_milik_sendiri(self, client, budi, ani, id_budi):
        res = client.get("/kegiatan", headers=ani["header"])
        assert res.json() == []
        assert res.headers["x-total-count"] == "0"
        milik_budi = client.get("/kegiatan", headers=budi["header"]).json()
        assert [k["id"] for k in milik_budi] == [id_budi]

    @pytest.mark.parametrize(
        ("method", "body"),
        [
            ("GET", None),
            ("PUT", {**KEGIATAN_BUDI, "judul": "Diubah Ani"}),
            ("PATCH", {"selesai": False}),
            ("DELETE", None),
        ],
    )
    def test_ani_tidak_bisa_menyentuh_kegiatan_budi(
        self, client, budi, ani, id_budi, method, body
    ):
        res = client.request(method, f"/kegiatan/{id_budi}", headers=ani["header"], json=body)
        # 404, bukan 403: Ani tidak bisa tahu bahwa id itu ada.
        assert res.status_code == 404
        assert res.json() == {"detail": "Kegiatan tidak ditemukan"}
        # Data Budi tetap utuh.
        asli = client.get(f"/kegiatan/{id_budi}", headers=budi["header"]).json()
        assert {k: asli[k] for k in KEGIATAN_BUDI} == KEGIATAN_BUDI

    def test_404_sama_untuk_id_orang_lain_dan_id_yang_tidak_ada(
        self, client, ani, id_budi
    ):
        orang_lain = client.get(f"/kegiatan/{id_budi}", headers=ani["header"])
        tidak_ada = client.get("/kegiatan/999", headers=ani["header"])
        assert orang_lain.status_code == tidak_ada.status_code == 404
        assert orang_lain.json() == tidak_ada.json()

    def test_user_id_di_badan_request_diabaikan(self, client, budi, ani, id_budi):
        # Ani mencoba membuat kegiatan atas nama Budi (user_id = 1).
        res = client.post(
            "/kegiatan", headers=ani["header"], json={**KEGIATAN_BUDI, "user_id": 1}
        )
        assert res.status_code == 201
        id_baru = res.json()["id"]
        ids_budi = [k["id"] for k in client.get("/kegiatan", headers=budi["header"]).json()]
        assert id_baru not in ids_budi

    def test_laporan_hanya_menghitung_milik_sendiri(self, client, budi, ani, id_budi):
        client.post(
            "/kegiatan",
            headers=ani["header"],
            json={**KEGIATAN_BUDI, "nominal": 99000, "kategori": "Hiburan"},
        )
        harian = client.get(
            "/laporan/harian?tanggal=2026-10-06", headers=budi["header"]
        ).json()
        assert harian["jumlah_kegiatan"] == 1
        assert harian["pengeluaran"] == 15000
        assert harian["per_kategori"] == [{"kategori": "Makan", "total": 15000}]

        rentang = client.get(
            "/laporan/rentang?mulai=2026-10-06&sampai=2026-10-06", headers=ani["header"]
        ).json()
        assert rentang[0]["pengeluaran"] == 99000
