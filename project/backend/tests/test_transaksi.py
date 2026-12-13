"""Transaksi tunai, struk, dan riwayat (US-08 sampai US-10, DESAIN-TEKNIS 6.1).

Logika umum diuji di SQLite. Penguncian baris dan kiriman bersamaan diuji
terhadap MySQL di `test_penguncian_mysql.py`.
"""

import re
import uuid
from datetime import date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.layanan.transaksi import nomor_transaksi
from app.models import (
    JenisPergerakan,
    MetodeBayar,
    PergerakanStok,
    Produk,
    StatusTransaksi,
    Transaksi,
    TransaksiItem,
)


def kunci() -> str:
    return str(uuid.uuid4())


@pytest.fixture
def bayar(client):
    """POST /transaksi tunai."""

    def _bayar(akun, item, uang=1_000_000, *, kunci_idempoten=None, metode="tunai"):
        return client.post(
            "/transaksi",
            json={
                "metode": metode,
                "uang_diterima": uang,
                "item": [{"produk_id": p, "jumlah": j} for p, j in item],
            },
            headers={**akun["header"], "Idempotency-Key": kunci_idempoten or kunci()},
        )

    return _bayar


def kartu_stok(buat_sesi, produk_id):
    with buat_sesi() as db:
        return db.scalars(
            select(PergerakanStok).where(PergerakanStok.produk_id == produk_id).order_by(PergerakanStok.id)
        ).all()


def stok(buat_sesi, produk_id):
    with buat_sesi() as db:
        return db.get(Produk, produk_id).stok


# ---------------------------------------------------------------------------
# Membuat transaksi tunai
# ---------------------------------------------------------------------------


def test_transaksi_tunai_membalas_struk_lengkap(bayar, kasir, buat_produk):
    croissant = buat_produk("Croissant", harga=15500, stok=12)
    baguette = buat_produk("Baguette", harga=17000, stok=5)

    res = bayar(kasir, [(croissant.id, 2), (baguette.id, 1)], uang=50000)

    assert res.status_code == 201
    struk = res.json()
    assert re.fullmatch(r"TRX-\d{8}-\d{4,}", struk["nomor"])
    assert struk["nomor"] == nomor_transaksi(datetime.fromisoformat(struk["waktu"]), struk["id"])
    assert struk["kasir"] == {"id": kasir["user"].id, "nama": kasir["user"].nama}
    assert struk["metode"] == "tunai"
    assert struk["status"] == "lunas"
    assert struk["item"] == [
        {"produk_id": croissant.id, "nama": "Croissant", "jumlah": 2, "harga": 15500, "subtotal": 31000},
        {"produk_id": baguette.id, "nama": "Baguette", "jumlah": 1, "harga": 17000, "subtotal": 17000},
    ]
    assert struk["total"] == 48000
    assert struk["uang_diterima"] == 50000
    assert struk["kembalian"] == 2000
    assert struk["pembayaran"] is None
    # Waktu WIB naif tanpa pecahan detik.
    assert "+" not in struk["waktu"] and "." not in struk["waktu"]


def test_stok_berkurang_dan_kartu_stok_mencatat_penjualan(bayar, kasir, buat_produk, buat_sesi):
    croissant = buat_produk("Croissant", stok=10)

    trx_id = bayar(kasir, [(croissant.id, 3)]).json()["id"]

    assert stok(buat_sesi, croissant.id) == 7
    kartu = kartu_stok(buat_sesi, croissant.id)
    assert [(k.jenis, k.jumlah, k.saldo) for k in kartu] == [
        (JenisPergerakan.produksi, 10, 10),
        (JenisPergerakan.penjualan, -3, 7),
    ]
    assert kartu[-1].transaksi_id == trx_id
    assert kartu[-1].dicatat_oleh is None


def test_harga_dari_basis_data_dan_disimpan_per_item(bayar, kasir, buat_produk, buat_sesi):
    # US-05 KP 3: perubahan harga hanya berlaku untuk transaksi baru.
    croissant = buat_produk("Croissant", harga=15000, stok=10)
    lama = bayar(kasir, [(croissant.id, 1)]).json()
    with buat_sesi() as db:
        db.get(Produk, croissant.id).harga = 16000
        db.commit()

    baru = bayar(kasir, [(croissant.id, 1)]).json()

    assert baru["total"] == 16000
    with buat_sesi() as db:
        harga = db.scalars(select(TransaksiItem.harga).order_by(TransaksiItem.id)).all()
    assert harga == [15000, 16000]
    assert lama["total"] == 15000


def test_produk_yang_sama_digabung_menjadi_satu_baris(bayar, kasir, buat_produk, buat_sesi):
    croissant = buat_produk("Croissant", stok=10)

    struk = bayar(kasir, [(croissant.id, 2), (croissant.id, 1)]).json()

    assert [(i["produk_id"], i["jumlah"]) for i in struk["item"]] == [(croissant.id, 3)]
    assert len(kartu_stok(buat_sesi, croissant.id)) == 2


def test_uang_pas_kembalian_nol(bayar, kasir, buat_produk):
    p = buat_produk(harga=12500, stok=1)
    res = bayar(kasir, [(p.id, 1)], uang=12500)
    assert res.status_code == 201
    assert res.json()["kembalian"] == 0


def test_uang_kurang_ditolak_tanpa_perubahan(bayar, kasir, buat_produk, buat_sesi):
    p = buat_produk(harga=12500, stok=3)

    res = bayar(kasir, [(p.id, 2)], uang=20000)

    assert res.status_code == 400
    assert res.json() == {"detail": "Uang diterima kurang dari total belanja Rp25.000"}
    assert stok(buat_sesi, p.id) == 3
    with buat_sesi() as db:
        assert db.scalar(select(Transaksi.id)) is None


def test_pemilik_juga_bisa_berjualan(bayar, pemilik, buat_produk):
    p = buat_produk(stok=1)
    res = bayar(pemilik, [(p.id, 1)])
    assert res.status_code == 201
    assert res.json()["kasir"]["id"] == pemilik["user"].id


# ---------------------------------------------------------------------------
# Stok tidak cukup (US-08 KP 4): 409, tidak ada yang tersimpan
# ---------------------------------------------------------------------------


def test_stok_kurang_409_menyebut_semua_produk_dan_sisa_stok(bayar, kasir, buat_produk, buat_sesi):
    cukup = buat_produk("Baguette", stok=5)
    kurang = buat_produk("Croissant", stok=1)
    habis = buat_produk("Banette", stok=0)

    res = bayar(kasir, [(cukup.id, 2), (kurang.id, 2), (habis.id, 1)])

    assert res.status_code == 409
    assert res.json() == {
        "detail": {
            "pesan": "Stok tidak cukup: Croissant (tersisa 1), Banette (habis)",
            "produk": [
                {"produk_id": kurang.id, "nama": "Croissant", "stok": 1, "diminta": 2},
                {"produk_id": habis.id, "nama": "Banette", "stok": 0, "diminta": 1},
            ],
        }
    }
    # Seluruh transaksi ditolak, termasuk produk yang stoknya cukup.
    assert stok(buat_sesi, cukup.id) == 5
    assert len(kartu_stok(buat_sesi, cukup.id)) == 1
    with buat_sesi() as db:
        assert db.scalar(select(Transaksi.id)) is None


def test_produk_yang_dinonaktifkan_ditolak_sebagai_tidak_dijual(bayar, kasir, buat_produk, buat_sesi):
    # Produk dinonaktifkan admin setelah katalog kasir dimuat.
    p = buat_produk("Banette", stok=5)
    with buat_sesi() as db:
        db.get(Produk, p.id).aktif = False
        db.commit()

    res = bayar(kasir, [(p.id, 1), (99999, 1)])

    assert res.status_code == 409
    detail = res.json()["detail"]
    assert detail["pesan"] == "Stok tidak cukup: Banette (tidak dijual lagi), Produk #99999 (tidak dijual lagi)"
    assert [(k["produk_id"], k["stok"]) for k in detail["produk"]] == [(p.id, 0), (99999, 0)]
    assert stok(buat_sesi, p.id) == 5


def test_stok_boleh_habis_tepat_nol(bayar, kasir, buat_produk, buat_sesi):
    p = buat_produk(stok=2)
    assert bayar(kasir, [(p.id, 2)]).status_code == 201
    assert stok(buat_sesi, p.id) == 0
    assert bayar(kasir, [(p.id, 1)]).status_code == 409


# ---------------------------------------------------------------------------
# Idempotensi (US-08 KP 5, UAT-05)
# ---------------------------------------------------------------------------


def test_kunci_sama_dikirim_ulang_membalas_transaksi_lama(bayar, kasir, buat_produk, buat_sesi):
    p = buat_produk(stok=10)
    k = kunci()

    pertama = bayar(kasir, [(p.id, 3)], kunci_idempoten=k)
    kedua = bayar(kasir, [(p.id, 3)], kunci_idempoten=k)

    assert pertama.status_code == 201
    assert kedua.status_code == 200
    assert kedua.json() == pertama.json()
    assert stok(buat_sesi, p.id) == 7
    with buat_sesi() as db:
        assert len(db.scalars(select(Transaksi)).all()) == 1


def test_kirim_ulang_tetap_dibalas_walau_stok_sudah_habis(bayar, kasir, buat_produk):
    # Unit terakhir terjual oleh kiriman pertama; kiriman ulang tidak boleh
    # dilaporkan sebagai stok habis.
    p = buat_produk(stok=1)
    k = kunci()
    pertama = bayar(kasir, [(p.id, 1)], kunci_idempoten=k)
    kedua = bayar(kasir, [(p.id, 1)], kunci_idempoten=k)
    assert (pertama.status_code, kedua.status_code) == (201, 200)
    assert kedua.json()["id"] == pertama.json()["id"]


def test_kunci_baru_membuat_transaksi_baru(bayar, kasir, buat_produk):
    p = buat_produk(stok=10)
    a = bayar(kasir, [(p.id, 1)]).json()
    b = bayar(kasir, [(p.id, 1)]).json()
    assert a["id"] != b["id"]


def test_kunci_yang_sama_untuk_isi_lain_ditolak(bayar, kasir, pemilik, buat_produk, buat_sesi):
    p = buat_produk(stok=10)
    k = kunci()
    bayar(kasir, [(p.id, 1)], kunci_idempoten=k)

    beda_isi = bayar(kasir, [(p.id, 2)], kunci_idempoten=k)
    beda_akun = bayar(pemilik, [(p.id, 1)], kunci_idempoten=k)

    for res in (beda_isi, beda_akun):
        assert res.status_code == 422
        assert res.json() == {"detail": "Kunci idempoten sudah dipakai untuk transaksi lain"}
    assert stok(buat_sesi, p.id) == 9


def test_kunci_gagal_karena_stok_boleh_dipakai_lagi(bayar, kasir, buat_produk, buat_sesi):
    # 409 tidak menyimpan apa pun, termasuk kuncinya.
    p = buat_produk(stok=1)
    k = kunci()
    assert bayar(kasir, [(p.id, 2)], kunci_idempoten=k).status_code == 409
    assert bayar(kasir, [(p.id, 1)], kunci_idempoten=k).status_code == 201


@pytest.mark.parametrize(
    "header",
    [None, "pendek", "x" * 65, "ada spasi di dalamnya", "kunci/miring"],
)
def test_idempotency_key_wajib_dan_berformat(client, kasir, buat_produk, header):
    p = buat_produk(stok=1)
    headers = dict(kasir["header"])
    if header is not None:
        headers["Idempotency-Key"] = header
    res = client.post(
        "/transaksi",
        json={"metode": "tunai", "uang_diterima": 99999, "item": [{"produk_id": p.id, "jumlah": 1}]},
        headers=headers,
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# Validasi request
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "badan",
    [
        {"metode": "tunai", "uang_diterima": 1000, "item": []},
        {"metode": "tunai", "item": [{"produk_id": 1, "jumlah": 1}]},
        {"metode": "tunai", "uang_diterima": 1000, "item": [{"produk_id": 1, "jumlah": 0}]},
        {"metode": "tunai", "uang_diterima": -1, "item": [{"produk_id": 1, "jumlah": 1}]},
        {"metode": "kartu", "uang_diterima": 1000, "item": [{"produk_id": 1, "jumlah": 1}]},
    ],
)
def test_badan_tidak_valid_422(client, kasir, badan):
    res = client.post("/transaksi", json=badan, headers={**kasir["header"], "Idempotency-Key": kunci()})
    assert res.status_code == 422


def test_uang_diterima_wajib_pesan_indonesia(client, kasir):
    res = client.post(
        "/transaksi",
        json={"metode": "tunai", "item": [{"produk_id": 1, "jumlah": 1}]},
        headers={**kasir["header"], "Idempotency-Key": kunci()},
    )
    assert "Uang diterima wajib diisi" in res.json()["detail"][0]["msg"]


def test_non_tunai_belum_tersedia(bayar, kasir, buat_produk):
    p = buat_produk(stok=1)
    res = bayar(kasir, [(p.id, 1)], metode="non_tunai")
    assert res.status_code == 400


def test_transaksi_butuh_login(client):
    assert client.post("/transaksi", json={}).status_code == 401
    assert client.get("/transaksi").status_code == 401
    assert client.get("/transaksi/1").status_code == 401


# ---------------------------------------------------------------------------
# Riwayat dan struk (US-09, US-10)
# ---------------------------------------------------------------------------


def _transaksi_lama(buat_sesi, kasir_id, waktu, produk_id, nomor):
    with buat_sesi() as db:
        db.add(
            Transaksi(
                nomor=nomor,
                kasir_id=kasir_id,
                waktu=waktu,
                total=15000,
                metode=MetodeBayar.tunai,
                status=StatusTransaksi.lunas,
                uang_diterima=20000,
                item=[TransaksiItem(produk_id=produk_id, jumlah=1, harga=15000, subtotal=15000)],
            )
        )
        db.commit()


def test_riwayat_kasir_hanya_miliknya_hari_ini_terbaru_dulu(client, bayar, kasir, pemilik, buat_produk, buat_sesi):
    p = buat_produk(stok=10)
    a = bayar(kasir, [(p.id, 1)]).json()
    b = bayar(kasir, [(p.id, 2)]).json()
    bayar(pemilik, [(p.id, 1)])
    _transaksi_lama(buat_sesi, kasir["user"].id, datetime.now() - timedelta(days=1), p.id, "TRX-KEMARIN")

    res = client.get("/transaksi", headers=kasir["header"])

    assert res.status_code == 200
    assert [t["id"] for t in res.json()] == [b["id"], a["id"]]
    assert res.json()[0] == {
        "id": b["id"],
        "nomor": b["nomor"],
        "waktu": b["waktu"],
        "kasir": b["kasir"],
        "total": b["total"],
        "metode": "tunai",
        "status": "lunas",
    }


def test_riwayat_kasir_mengabaikan_kasir_id(client, bayar, kasir, pemilik, buat_produk):
    p = buat_produk(stok=10)
    bayar(pemilik, [(p.id, 1)])
    res = client.get("/transaksi", params={"kasir_id": pemilik["user"].id}, headers=kasir["header"])
    assert res.json() == []


def test_riwayat_pemilik_semua_dan_bisa_disaring(client, bayar, kasir, pemilik, buat_produk):
    p = buat_produk(stok=10)
    milik_kasir = bayar(kasir, [(p.id, 1)]).json()
    milik_pemilik = bayar(pemilik, [(p.id, 1)]).json()

    semua = client.get("/transaksi", headers=pemilik["header"]).json()
    disaring = client.get("/transaksi", params={"kasir_id": kasir["user"].id}, headers=pemilik["header"]).json()

    assert {t["id"] for t in semua} == {milik_kasir["id"], milik_pemilik["id"]}
    assert [t["id"] for t in disaring] == [milik_kasir["id"]]


def test_riwayat_tanggal_lain(client, kasir, buat_produk, buat_sesi):
    p = buat_produk()
    _transaksi_lama(buat_sesi, kasir["user"].id, datetime(2026, 12, 1, 23, 59, 59), p.id, "TRX-A")
    _transaksi_lama(buat_sesi, kasir["user"].id, datetime(2026, 12, 2, 0, 0, 0), p.id, "TRX-B")

    def nomor(tanggal):
        res = client.get("/transaksi", params={"tanggal": tanggal}, headers=kasir["header"])
        return [t["nomor"] for t in res.json()]

    assert nomor("2026-12-01") == ["TRX-A"]
    assert nomor("2026-12-02") == ["TRX-B"]
    assert nomor(date.today().isoformat()) == []


def test_struk_bisa_dibuka_lagi(client, bayar, kasir, buat_produk):
    p = buat_produk("Croissant", stok=5)
    dibuat = bayar(kasir, [(p.id, 2)], uang=50000).json()

    res = client.get(f"/transaksi/{dibuat['id']}", headers=kasir["header"])

    assert res.status_code == 200
    assert res.json() == dibuat


def test_struk_kasir_lain_404_tetapi_pemilik_boleh(client, bayar, kasir, pemilik, buat_user, buat_produk):
    from .conftest import bearer, masuk

    p = buat_produk(stok=5)
    trx = bayar(kasir, [(p.id, 1)]).json()
    lain = buat_user("dedi@roti.test")
    header_lain = bearer(masuk(client, lain.email).json()["access_token"])

    assert client.get(f"/transaksi/{trx['id']}", headers=header_lain).status_code == 404
    assert client.get(f"/transaksi/{trx['id']}", headers=pemilik["header"]).status_code == 200
    assert client.get("/transaksi/999999", headers=pemilik["header"]).json() == {
        "detail": "Transaksi tidak ditemukan"
    }
