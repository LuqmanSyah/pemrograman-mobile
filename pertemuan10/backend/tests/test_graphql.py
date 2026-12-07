"""Endpoint /graphql: auth, CRUD, validasi, isolasi data, dan laporan.

Hasil GraphQL harus sama dengan REST karena keduanya memakai app/layanan.
"""

import pytest

from .conftest import bearer
from .test_isolasi import KEGIATAN_BUDI

FIELD_KEGIATAN = "id judul tanggal selesai tipe nominal kategori"


def gql(client, query: str, header: dict | None = None, **variables):
    return client.post(
        "/graphql", json={"query": query, "variables": variables}, headers=header or {}
    )


def data(res) -> dict:
    """Respons sukses: HTTP 200 tanpa `errors`."""
    assert res.status_code == 200, res.text
    body = res.json()
    assert "errors" not in body, body["errors"]
    return body["data"]


def galat(res) -> dict:
    """Galat GraphQL tetap HTTP 200; detailnya ada di `errors`."""
    assert res.status_code == 200, res.text
    errors = res.json()["errors"]
    assert len(errors) == 1, errors
    return errors[0]


TAMBAH = f"""
mutation ($data: KegiatanInput!) {{
  tambah_kegiatan(data: $data) {{ {FIELD_KEGIATAN} }}
}}
"""


@pytest.fixture
def id_budi(client, budi) -> int:
    k = data(gql(client, TAMBAH, budi["header"], data=KEGIATAN_BUDI))["tambah_kegiatan"]
    return k["id"]


class TestAuth:
    def test_tanpa_token_galat_unauthenticated(self, client):
        e = galat(gql(client, "{ me { id } }"))
        assert e["extensions"]["code"] == "UNAUTHENTICATED"

    def test_tanpa_token_mutation_ditolak(self, client):
        e = galat(gql(client, TAMBAH, data=KEGIATAN_BUDI))
        assert e["extensions"]["code"] == "UNAUTHENTICATED"

    def test_introspeksi_tanpa_token_boleh(self, client):
        # GraphiQL membutuhkan ini untuk autocomplete schema.
        assert data(gql(client, "{ __schema { queryType { name } } }")) == {
            "__schema": {"queryType": {"name": "Query"}}
        }

    def test_token_rusak_http_401(self, client):
        # Harus 401 (bukan 200 + errors) agar ApiClient di Flutter me-refresh token.
        res = gql(client, "{ me { id } }", bearer("bukan-token"))
        assert res.status_code == 401
        assert res.headers["www-authenticate"] == "Bearer"

    def test_refresh_token_tidak_diterima_sebagai_access(self, client, budi):
        res = gql(client, "{ me { id } }", bearer(budi["refresh_token"]))
        assert res.status_code == 401

    def test_me(self, client, budi):
        me = data(gql(client, "{ me { nama email target_harian } }", budi["header"]))["me"]
        assert me == {"nama": "Budi", "email": "budi@contoh.id", "target_harian": 20000}

    def test_password_hash_tidak_ada_di_schema(self, client, budi):
        e = galat(gql(client, "{ me { password_hash } }", budi["header"]))
        assert "password_hash" in e["message"]


class TestKegiatan:
    def test_tambah_lalu_detail(self, client, budi, id_budi):
        q = f"query ($id: Int!) {{ detail_kegiatan(id: $id) {{ {FIELD_KEGIATAN} }} }}"
        k = data(gql(client, q, budi["header"], id=id_budi))["detail_kegiatan"]
        assert k == {"id": id_budi, **KEGIATAN_BUDI}

    def test_daftar_total_dan_filter(self, client, budi, id_budi):
        lain = {**KEGIATAN_BUDI, "judul": "Gaji", "tipe": "pemasukan", "selesai": False}
        data(gql(client, TAMBAH, budi["header"], data=lain))
        q = """
        query ($tipe: Tipe, $limit: Int!) {
          kegiatan(tipe: $tipe, limit: $limit) { total items { judul } }
        }
        """
        semua = data(gql(client, q, budi["header"], tipe=None, limit=1))["kegiatan"]
        # total dihitung sebelum limit; yang belum selesai tampil lebih dulu.
        assert semua == {"total": 2, "items": [{"judul": "Gaji"}]}
        keluar = data(gql(client, q, budi["header"], tipe="pengeluaran", limit=50))
        assert keluar["kegiatan"] == {"total": 1, "items": [{"judul": "Makan siang"}]}

    def test_sama_dengan_rest(self, client, budi, id_budi):
        q = "{ kegiatan { items { id judul tanggal created_at updated_at } } }"
        lewat_gql = data(gql(client, q, budi["header"]))["kegiatan"]["items"]
        lewat_rest = client.get("/kegiatan", headers=budi["header"]).json()
        kolom = ("id", "judul", "tanggal", "created_at", "updated_at")
        assert lewat_gql == [{k: r[k] for k in kolom} for r in lewat_rest]

    def test_ubah_sebagian(self, client, budi, id_budi):
        q = """
        mutation ($id: Int!) {
          ubah_kegiatan(id: $id, data: {selesai: false}) { selesai judul nominal }
        }
        """
        k = data(gql(client, q, budi["header"], id=id_budi))["ubah_kegiatan"]
        assert k == {"selesai": False, "judul": "Makan siang", "nominal": 15000}

    def test_ubah_sebagian_tetap_cek_aturan_bisnis(self, client, budi, id_budi):
        # Hasil gabungan (pengeluaran + kategori tidak sah) harus ditolak.
        q = """
        mutation ($id: Int!) {
          ubah_kegiatan(id: $id, data: {kategori: "Liburan"}) { id }
        }
        """
        e = galat(gql(client, q, budi["header"], id=id_budi))
        assert e["extensions"]["code"] == "BAD_USER_INPUT"
        assert "kategori pengeluaran" in e["message"]

    def test_ganti(self, client, budi, id_budi):
        q = f"""
        mutation ($id: Int!, $data: KegiatanInput!) {{
          ganti_kegiatan(id: $id, data: $data) {{ {FIELD_KEGIATAN} }}
        }}
        """
        baru = {"judul": "Belajar", "tanggal": "2026-10-07"}
        k = data(gql(client, q, budi["header"], id=id_budi, data=baru))["ganti_kegiatan"]
        # Field yang tidak dikirim kembali ke nilai bawaan (seperti PUT).
        assert k == {
            "id": id_budi,
            **baru,
            "selesai": False,
            "tipe": "tanpa",
            "nominal": 0,
            "kategori": "-",
        }

    def test_hapus(self, client, budi, id_budi):
        q = "mutation ($id: Int!) { hapus_kegiatan(id: $id) }"
        assert data(gql(client, q, budi["header"], id=id_budi)) == {"hapus_kegiatan": True}
        assert client.get(f"/kegiatan/{id_budi}", headers=budi["header"]).status_code == 404

    @pytest.mark.parametrize(
        ("perubahan", "pesan"),
        [
            ({"judul": "   "}, "judul wajib diisi"),
            ({"nominal": 0}, "nominal wajib lebih dari 0"),
            ({"kategori": "Liburan"}, "kategori pengeluaran harus salah satu dari"),
        ],
    )
    def test_validasi_sama_dengan_rest(self, client, budi, perubahan, pesan):
        e = galat(gql(client, TAMBAH, budi["header"], data={**KEGIATAN_BUDI, **perubahan}))
        assert e["extensions"]["code"] == "BAD_USER_INPUT"
        assert pesan in e["message"]
        assert e["extensions"]["detail"]  # daftar galat Pydantic untuk klien
        assert client.get("/kegiatan", headers=budi["header"]).json() == []

    def test_tipe_salah_ditolak_graphql(self, client, budi):
        # Nilai enum yang tidak ada ditolak GraphQL sebelum resolver dijalankan.
        res = gql(client, TAMBAH, budi["header"], data={**KEGIATAN_BUDI, "tipe": "hadiah"})
        assert "errors" in res.json()

    @pytest.mark.parametrize("args", ["limit: 0", "limit: 201", "offset: -1"])
    def test_limit_offset_dibatasi(self, client, budi, args):
        e = galat(gql(client, f"{{ kegiatan({args}) {{ total }} }}", budi["header"]))
        assert e["extensions"]["code"] == "BAD_USER_INPUT"


class TestIsolasi:
    def test_daftar_hanya_milik_sendiri(self, client, ani, id_budi):
        q = "{ kegiatan { total items { id } } }"
        assert data(gql(client, q, ani["header"]))["kegiatan"] == {"total": 0, "items": []}

    def test_detail_milik_orang_lain_null(self, client, ani, id_budi):
        q = "query ($id: Int!) { detail_kegiatan(id: $id) { id } }"
        # null, sama persis dengan id yang tidak ada.
        assert data(gql(client, q, ani["header"], id=id_budi)) == {"detail_kegiatan": None}
        assert data(gql(client, q, ani["header"], id=999)) == {"detail_kegiatan": None}

    @pytest.mark.parametrize(
        "mutation",
        [
            "ubah_kegiatan(id: $id, data: {selesai: false}) { id }",
            'ganti_kegiatan(id: $id, data: {judul: "Diubah Ani", tanggal: "2026-10-06"}) { id }',
            "hapus_kegiatan(id: $id)",
        ],
    )
    def test_ani_tidak_bisa_mengubah_milik_budi(self, client, budi, ani, id_budi, mutation):
        e = galat(gql(client, f"mutation ($id: Int!) {{ {mutation} }}", ani["header"], id=id_budi))
        assert e["extensions"]["code"] == "NOT_FOUND"
        assert e["message"] == "Kegiatan tidak ditemukan"
        asli = client.get(f"/kegiatan/{id_budi}", headers=budi["header"]).json()
        assert {k: asli[k] for k in KEGIATAN_BUDI} == KEGIATAN_BUDI


class TestLaporan:
    def test_harian_sama_dengan_rest(self, client, budi, id_budi):
        q = """
        query ($t: Date!) {
          laporan_harian(tanggal: $t) {
            tanggal jumlah_kegiatan selesai pemasukan pengeluaran tabungan
            pemasukan_selesai pengeluaran_selesai per_kategori { kategori total }
          }
        }
        """
        lewat_gql = data(gql(client, q, budi["header"], t="2026-10-06"))["laporan_harian"]
        lewat_rest = client.get(
            "/laporan/harian?tanggal=2026-10-06", headers=budi["header"]
        ).json()
        assert lewat_gql == lewat_rest

    def test_rentang_sama_dengan_rest(self, client, budi, id_budi):
        q = """
        query { laporan_rentang(mulai: "2026-10-05", sampai: "2026-10-07") {
          tanggal jumlah_kegiatan selesai pemasukan pengeluaran tabungan
          pemasukan_selesai pengeluaran_selesai
        } }
        """
        lewat_gql = data(gql(client, q, budi["header"]))["laporan_rentang"]
        lewat_rest = client.get(
            "/laporan/rentang?mulai=2026-10-05&sampai=2026-10-07", headers=budi["header"]
        ).json()
        assert lewat_gql == lewat_rest
        assert [h["pengeluaran"] for h in lewat_gql] == [0, 15000, 0]

    @pytest.mark.parametrize(
        ("mulai", "sampai", "pesan"),
        [
            ("2026-10-07", "2026-10-01", "tidak boleh sebelum"),
            ("2026-10-01", "2026-11-01", "maksimal 31 hari"),
        ],
    )
    def test_rentang_tidak_valid(self, client, budi, mulai, sampai, pesan):
        q = "query ($m: Date!, $s: Date!) { laporan_rentang(mulai: $m, sampai: $s) { tanggal } }"
        e = galat(gql(client, q, budi["header"], m=mulai, s=sampai))
        assert e["extensions"]["code"] == "BAD_USER_INPUT"
        assert pesan in e["message"]


def test_beranda_satu_request(client, budi, id_budi):
    """Keunggulan GraphQL: data Beranda (daftar + ringkasan) dalam satu request."""
    q = """
    query Beranda($t: Date!) {
      kegiatan(tanggal: $t) { items { judul nominal selesai } }
      laporan_harian(tanggal: $t) { tabungan pengeluaran_selesai }
    }
    """
    assert data(gql(client, q, budi["header"], t="2026-10-06")) == {
        "kegiatan": {"items": [{"judul": "Makan siang", "nominal": 15000, "selesai": True}]},
        "laporan_harian": {"tabungan": -15000, "pengeluaran_selesai": 15000},
    }


def test_galat_tak_terduga_disamarkan(client, budi, monkeypatch, caplog):
    """Detail exception internal tidak boleh sampai ke klien, tetapi tetap
    tercatat di log server untuk debugging."""
    from app.layanan import laporan

    def rusak(*_):
        raise RuntimeError("password database: rahasia")

    monkeypatch.setattr(laporan, "harian", rusak)
    e = galat(gql(client, '{ laporan_harian(tanggal: "2026-10-06") { tabungan } }', budi["header"]))
    assert e["message"] == "Terjadi kesalahan di server"
    assert e["extensions"]["code"] == "INTERNAL_SERVER_ERROR"
    assert "rahasia" not in str(e)
    assert "password database: rahasia" in caplog.text


def test_galat_wajar_tidak_mengotori_log(client, ani, id_budi, caplog):
    q = "mutation ($id: Int!) { hapus_kegiatan(id: $id) }"
    galat(gql(client, q, ani["header"], id=id_budi))
    galat(gql(client, "{ me { id } }"))
    assert not [r for r in caplog.records if r.name == "strawberry.execution"]
