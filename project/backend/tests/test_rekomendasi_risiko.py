"""Rekomendasi produksi (PRD 5.7, US-21), profil jam dan risiko habis
(PRD 5.9, US-22), serta GET /internal/rekomendasi (US-15 KP 2)."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal

import numpy as np
import pytest

from app.layanan import profil_jam, rekomendasi, risiko
from app.ml.simulasi import rekomendasi as rekomendasi_simulasi
from app.models import MetodePrediksi, Pengaturan, Prediksi, StatusTransaksi

SENIN = date(2026, 12, 14)


@pytest.fixture
def isi_prediksi(buat_sesi):
    def _isi(produk, tanggal, nilai, sigma=0.0, metode=MetodePrediksi.model):
        with buat_sesi() as db:
            db.add(Prediksi(produk_id=produk.id, tanggal=tanggal, nilai=nilai, simpangan_galat=sigma, metode=metode))
            db.commit()

    return _isi


@pytest.fixture
def atur_k(buat_sesi):
    def _atur(k: float, hari_tutup=()):
        with buat_sesi() as db:
            p = db.get(Pengaturan, 1) or Pengaturan(id=1, jam_pelatihan=time(23))
            p.faktor_pengaman = Decimal(str(k))
            p.hari_tutup = list(hari_tutup)
            db.add(p)
            db.commit()

    return _atur


# ----- Rumus PRD 5.7 -----


@pytest.mark.parametrize(
    ("prediksi", "sigma", "k", "stok", "harapan"),
    [
        (57.6, 7.2, 0.5, 0, 62),  # contoh wireframe P02/W16: 58 + 4 − 0
        (57.6, 7.2, 0.0, 0, 58),
        (57.6, 7.2, 1.0, 0, 65),
        (24.0, 3.9, 0.5, 30, 0),  # stok layak lebih banyak: tidak perlu produksi
        (0.0, 0.0, 0.5, 0, 0),
        (60.0, 2.0, 0.5, 0, 61),  # tepat bulat: ceil(61.0) = 61, bukan 62
    ],
)
def test_rumus_sama_dengan_simulasi_ks2(prediksi, sigma, k, stok, harapan):
    assert rekomendasi.hitung_jumlah(prediksi, sigma, k, stok) == harapan
    assert int(rekomendasi_simulasi(np.array([prediksi]), np.array([sigma]), k, stok)[0]) == harapan


def test_rekomendasi_memakai_stok_layak_dan_k_dari_pengaturan(buat_sesi, buat_produk, isi_prediksi, atur_k):
    croissant = buat_produk("Croissant", stok=5)  # umur simpan 1: stok kemarin tidak dihitung
    cookie = buat_produk("Cookie Cokelat", stok=30, umur_simpan=5)
    isi_prediksi(croissant, SENIN, 57.6, 7.2)
    isi_prediksi(cookie, SENIN, 24.0, 3.9)
    atur_k(0.5)

    with buat_sesi() as db:
        hasil = rekomendasi.hitung(db, SENIN)
    assert [(r.produk.nama, r.jumlah) for r in hasil] == [("Croissant", 62), ("Cookie Cokelat", 0)]
    c = hasil[0]
    # "Prediksi 58 + pengaman 4 − stok layak 0" (wireframe P02).
    assert (c.prediksi_bulat, c.pengaman, c.stok_layak_jual, c.kebutuhan) == (58, 4, 0, 62)
    assert hasil[1].stok_layak_jual == 30

    # US-25 KP 2: perubahan k langsung berlaku tanpa melatih ulang.
    atur_k(1.0)
    with buat_sesi() as db:
        assert rekomendasi.hitung(db, SENIN)[0].jumlah == 65


def test_produk_tanpa_permintaan_tidak_ditampilkan(buat_sesi, buat_produk, isi_prediksi, atur_k):
    laris = buat_produk("Croissant")
    sepi = buat_produk("Kue Musiman")
    isi_prediksi(laris, SENIN, 10.0, 1.0)
    isi_prediksi(sepi, SENIN, 0.0, 0.0)  # kebutuhan 0: tidak ada yang perlu dibuat
    atur_k(0.5)
    with buat_sesi() as db:
        assert [r.produk.nama for r in rekomendasi.hitung(db, SENIN)] == ["Croissant"]


def test_hari_tutup_baru_langsung_berlaku(buat_sesi, buat_produk, isi_prediksi, atur_k):
    """Prediksi Rabu sudah tersimpan, lalu admin menjadikan Rabu hari tutup:
    rekomendasi dan grafik langsung menganggapnya tutup tanpa melatih ulang."""
    from app.layanan import prediksi as layanan_prediksi

    rabu = SENIN + timedelta(days=2)
    croissant = buat_produk("Croissant")
    for i in range(7):
        isi_prediksi(croissant, SENIN + timedelta(days=i), 50.0, 2.0)
    atur_k(0.5, hari_tutup=[3])

    with buat_sesi() as db:
        assert rekomendasi.hitung(db, rabu) == []
        assert rekomendasi.hitung(db, SENIN)[0].jumlah == 51
        titik = layanan_prediksi.grafik(db, croissant.id, SENIN, 28, 7).prediksi
        assert [(t.nilai, t.tutup) for t in titik[1:4]] == [(50.0, False), (None, True), (50.0, False)]
        hari = layanan_prediksi.daftar(db, SENIN)[0].hari
        assert hari[2].tutup and hari[2].nilai is None


def test_rekomendasi_tanpa_produk_nonaktif_dan_tanggal_lain(buat_sesi, buat_produk, isi_prediksi):
    aktif = buat_produk("Baguette")
    nonaktif = buat_produk("Banette", aktif=False)
    kategori_mati = buat_produk("Kue musiman", kategori="Musiman", kategori_aktif=False)
    for p in (aktif, nonaktif, kategori_mati):
        isi_prediksi(p, SENIN, 10.0)
    isi_prediksi(aktif, SENIN + timedelta(days=1), 20.0)
    with buat_sesi() as db:
        assert [r.produk.nama for r in rekomendasi.hitung(db, SENIN)] == ["Baguette"]
        assert rekomendasi.hitung(db, SENIN + timedelta(days=1))[0].jumlah == 20
        assert rekomendasi.hitung(db, SENIN + timedelta(days=5)) == []


# ----- Endpoint internal untuk form Produksi -----


def test_internal_rekomendasi_butuh_token(client, internal_header):
    assert client.get("/internal/rekomendasi").status_code == 403
    assert client.get("/internal/rekomendasi", headers={"X-Internal-Token": "salah"}).status_code == 403
    assert client.get("/internal/rekomendasi", headers=internal_header).status_code == 200


def test_internal_rekomendasi_tanpa_token_dikonfigurasi_selalu_ditolak(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "internal_token", "")
    assert client.get("/internal/rekomendasi", headers={"X-Internal-Token": ""}).status_code == 403


def test_internal_rekomendasi_sama_dengan_graphql(client, internal_header, pemilik, jam_tetap, buat_produk, isi_prediksi, atur_k):
    """UAT-14: form Produksi panel dan aplikasi memakai rumus yang sama."""
    jam_tetap(datetime.combine(SENIN, time(6)))
    a = buat_produk("Croissant")
    b = buat_produk("Pain au Chocolat")
    isi_prediksi(a, SENIN, 57.6, 7.2)
    isi_prediksi(b, SENIN, 35.2, 5.1)
    atur_k(0.5)

    rest = client.get("/internal/rekomendasi", headers=internal_header).json()
    gql = client.post(
        "/graphql",
        json={"query": "{ rekomendasiProduksi(tanggal: \"2026-12-14\") { produk { id } jumlah prediksi } }"},
        headers=pemilik["header"],
    ).json()["data"]["rekomendasiProduksi"]
    assert [(r["produk_id"], r["jumlah"]) for r in rest] == [(g["produk"]["id"], g["jumlah"]) for g in gql]
    assert rest[0] | {"nama": "Croissant", "kategori": "Roti", "jumlah": 62, "pengaman": 4} == rest[0]
    assert rest[0]["tanggal"] == "2026-12-14"


# ----- Profil jam -----


def _profil_satu_hari(porsi_per_jam: dict[int, float]) -> profil_jam.ProfilJam:
    baris = tuple(porsi_per_jam.get(j, 0.0) for j in range(24))
    return profil_jam.ProfilJam(tuple(baris for _ in range(7)))


def test_sisa_proporsi_sebelum_selama_dan_setelah_jam_buka():
    profil = _profil_satu_hari({8: 0.4, 12: 0.4, 17: 0.2})
    def senin(j, m=0):
        return datetime.combine(SENIN, time(j, m))

    assert profil.sisa_proporsi(senin(6)) == pytest.approx(1.0)  # sebelum buka
    assert profil.sisa_proporsi(senin(8, 30)) == pytest.approx(0.8)  # setengah jam 8 tersisa
    assert profil.sisa_proporsi(senin(12)) == pytest.approx(0.6)
    assert profil.sisa_proporsi(senin(14)) == pytest.approx(0.2)  # jeda siang
    assert profil.sisa_proporsi(senin(18)) == pytest.approx(0.0)  # sudah tutup
    assert profil_jam.batas_hari_lengkap(profil, senin(14)) == SENIN
    assert profil_jam.batas_hari_lengkap(profil, senin(23)) == SENIN + timedelta(days=1)


def test_profil_dari_data_dan_hari_tanpa_data_memakai_gabungan(buat_sesi, buat_produk, buat_transaksi):
    p = buat_produk("Croissant")
    minggu_lalu = SENIN - timedelta(days=7)  # Senin
    buat_transaksi(datetime.combine(minggu_lalu, time(8, 15)), {p: 3})
    buat_transaksi(datetime.combine(minggu_lalu, time(17, 5)), {p: 1})
    buat_transaksi(datetime.combine(minggu_lalu + timedelta(days=1), time(9)), {p: 2})  # Selasa
    # Transaksi uji tidak ikut membentuk profil.
    buat_transaksi(datetime.combine(minggu_lalu, time(20)), {p: 50}, nomor_trx="UJI-1")
    # Transaksi hari ini (belum selesai) tidak dipakai.
    buat_transaksi(datetime.combine(SENIN, time(7)), {p: 9})

    with buat_sesi() as db:
        profil = profil_jam.hitung(db, SENIN)
    assert profil.porsi[0][8] == pytest.approx(0.75)
    assert profil.porsi[0][17] == pytest.approx(0.25)
    assert profil.porsi[0][20] == 0
    assert profil.porsi[1][9] == pytest.approx(1.0)
    # Rabu tanpa data: gabungan Senin dan Selasa (3 + 1 + 2 = 6 unit).
    assert profil.porsi[2][8] == pytest.approx(3 / 6)
    assert profil.data_sampai == minggu_lalu + timedelta(days=1)


# ----- Risiko habis -----


def test_berisiko_habis_pada_siang_hari(buat_sesi, buat_produk, buat_transaksi, isi_prediksi):
    """UAT-13: stok di bawah perkiraan sisa permintaan pada siang hari."""
    tartelette = buat_produk("Tartelette Stroberi", stok=6)
    croissant = buat_produk("Croissant", stok=40)
    banette = buat_produk("Banette", stok=0)
    # Profil: separuh penjualan sebelum jam 12, separuh setelahnya.
    for hari in range(1, 8):
        t = SENIN - timedelta(days=hari)
        buat_transaksi(datetime.combine(t, time(9)), {croissant: 10})
        buat_transaksi(datetime.combine(t, time(15)), {croissant: 10})
    isi_prediksi(tartelette, SENIN, 22.0)
    isi_prediksi(croissant, SENIN, 60.0)
    isi_prediksi(banette, SENIN, 30.0)

    with buat_sesi() as db:
        siang = risiko.hitung(db, datetime.combine(SENIN, time(12)))
        malam = risiko.hitung(db, datetime.combine(SENIN, time(19)))
        pagi = risiko.hitung(db, datetime.combine(SENIN, time(6)))

    assert [(r.produk.nama, r.stok, r.perkiraan_terjual, r.selisih) for r in siang] == [
        ("Tartelette Stroberi", 6, 11, -5)
    ]
    assert malam == []  # setelah tutup tidak ada yang berisiko
    # Sebelum buka seluruh prediksi masih tersisa: croissant 40 < 60 ikut berisiko.
    assert [r.produk.nama for r in pagi] == ["Croissant", "Tartelette Stroberi"]
    # Produk berstok 0 sudah "Habis", bukan "berisiko habis".
    assert all(r.produk.nama != "Banette" for r in siang + pagi)


def test_berisiko_habis_status_lain_tidak_membentuk_profil(buat_sesi, buat_produk, buat_transaksi):
    p = buat_produk("Croissant")
    buat_transaksi(datetime.combine(SENIN - timedelta(days=1), time(9)), {p: 1}, status=StatusTransaksi.gagal)
    with buat_sesi() as db:
        profil = profil_jam.hitung(db, SENIN)
    assert profil.data_sampai is None
    assert profil.sisa_proporsi(datetime.combine(SENIN, time(12))) == 1.0
