"""Ringkasan penjualan (US-26, US-27, US-28) dan GraphQL hanya baca
(DESAIN-TEKNIS 5.3): akses, dashboard satu request, prediksi, laporan."""

from datetime import date, datetime, time, timedelta

import pytest

from app.layanan import ringkasan
from app.models import (
    JenisPenyesuaian,
    JenisPergerakan,
    MetodeBayar,
    MetodePrediksi,
    ModelVersi,
    Peran,
    Prediksi,
    StatusPelatihan,
    StatusTransaksi,
)

from .conftest import bearer, masuk

SENIN = date(2026, 12, 14)


def w(t: date, j: int, m: int = 0) -> datetime:
    return datetime.combine(t, time(j, m))


@pytest.fixture
def toko(buat_produk, buat_transaksi):
    """Penjualan hari ini dan Senin minggu lalu."""
    croissant = buat_produk("Croissant", harga=20_000, stok=10)
    baguette = buat_produk("Baguette", harga=15_000, stok=4)
    lalu = SENIN - timedelta(days=7)
    buat_transaksi(w(SENIN, 8, 5), {croissant: 3, baguette: 1})  # 75.000
    buat_transaksi(w(SENIN, 9, 41), {croissant: 1}, metode=MetodeBayar.non_tunai)  # 20.000
    buat_transaksi(w(SENIN, 10), {baguette: 5}, status=StatusTransaksi.gagal)  # tidak dihitung
    buat_transaksi(w(lalu, 9), {baguette: 2})  # 30.000
    buat_transaksi(w(lalu - timedelta(days=1), 9), {croissant: 1})  # Minggu, 20.000
    return {"croissant": croissant, "baguette": baguette}


# ----- Layanan ringkasan -----


def test_ringkasan_hari_hanya_lunas(buat_sesi, toko):
    with buat_sesi() as db:
        r = ringkasan.ringkasan_hari(db, SENIN)
        lalu = ringkasan.ringkasan_hari(db, SENIN - timedelta(days=7))
        kosong = ringkasan.ringkasan_hari(db, SENIN + timedelta(days=1))
    assert (r.omzet, r.jumlah_transaksi, r.jumlah_non_tunai, r.rata_rata_transaksi) == (95_000, 2, 1, 47_500)
    assert (lalu.omzet, lalu.jumlah_transaksi) == (30_000, 1)
    assert (kosong.omzet, kosong.rata_rata_transaksi) == (0, 0)


def test_omzet_harian_terlaris_dan_metode(buat_sesi, toko):
    with buat_sesi() as db:
        harian = ringkasan.omzet_harian(db, SENIN, 9)
        terlaris = ringkasan.produk_terlaris(db, SENIN)
        metode = ringkasan.porsi_metode(db, SENIN)
        terakhir = ringkasan.transaksi_terakhir(db, SENIN)
    assert harian[0].tanggal == SENIN - timedelta(days=8)
    assert [t.omzet for t in harian] == [20_000, 30_000, 0, 0, 0, 0, 0, 0, 95_000]
    assert [(t.produk.nama, t.unit, t.omzet) for t in terlaris] == [("Croissant", 4, 80_000), ("Baguette", 1, 15_000)]
    assert [(m.metode, m.jumlah_transaksi, m.omzet) for m in metode] == [
        (MetodeBayar.tunai, 1, 75_000),
        (MetodeBayar.non_tunai, 1, 20_000),
    ]
    assert terakhir == w(SENIN, 9, 41)


def test_laporan_penjualan_per_minggu_dan_bulan(buat_sesi, buat_produk, buat_transaksi):
    p = buat_produk("Croissant", harga=10_000)
    for t in (date(2026, 11, 29), date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 7)):
        buat_transaksi(w(t, 9), {p: 2})
    with buat_sesi() as db:
        minggu = ringkasan.laporan_penjualan(db, date(2026, 11, 28), date(2026, 12, 8), ringkasan.Kelompok.minggu)
        bulan = ringkasan.laporan_penjualan(db, date(2026, 11, 28), date(2026, 12, 8), ringkasan.Kelompok.bulan)
    # Minggu ISO (Senin-Minggu), dipotong di tepi rentang.
    assert [(p.mulai, p.sampai, p.omzet, p.hari_buka) for p in minggu.per_periode] == [
        (date(2026, 11, 28), date(2026, 11, 29), 20_000, 1),
        (date(2026, 11, 30), date(2026, 12, 6), 40_000, 2),
        (date(2026, 12, 7), date(2026, 12, 8), 20_000, 1),
    ]
    assert [(p.mulai, p.omzet, p.unit) for p in bulan.per_periode] == [
        (date(2026, 11, 28), 40_000, 4),
        (date(2026, 12, 1), 40_000, 4),
    ]
    assert (minggu.total.omzet, minggu.total.unit, minggu.total.jumlah_transaksi, minggu.total.hari_buka) == (80_000, 8, 4, 4)
    assert [(x.produk.nama, x.unit) for x in minggu.per_produk] == [("Croissant", 8)]


def test_per_jam_dibagi_hari_buka_dan_sisa_dalam_rupiah(buat_sesi, buat_produk, buat_transaksi):
    from app.layanan import stok as layanan_stok

    p = buat_produk("Croissant", harga=20_000, stok=10)
    buat_transaksi(w(SENIN - timedelta(days=7), 8), {p: 4})
    buat_transaksi(w(SENIN, 8), {p: 2})
    buat_transaksi(w(SENIN, 8, 30), {p: 2})
    with buat_sesi() as db:
        layanan_stok.terapkan(
            db,
            [layanan_stok.PerubahanStok(p.id, JenisPergerakan.penyesuaian, -3, JenisPenyesuaian.sisa, dicatat_oleh="Admin", keterangan="Sisa akhir hari")],
        )
        db.commit()
        sel = ringkasan.penjualan_per_jam(db, SENIN - timedelta(days=7), SENIN)
        sisa = ringkasan.laporan_sisa(db, date.today() - timedelta(days=1), date.today(), ringkasan.Kelompok.hari)
    assert [(s.hari, s.jam, s.rata_rata_unit) for s in sel] == [(1, 8, 4.0)]  # (4 + 4) / 2 Senin
    assert (sisa.total_unit, sisa.total_nilai) == (3, 60_000)
    assert [(s.produk.nama, s.unit, s.nilai) for s in sisa.per_produk] == [("Croissant", 3, 60_000)]


def test_rentang_laporan_divalidasi(buat_sesi):
    with buat_sesi() as db, pytest.raises(ringkasan.RentangTidakValid):
        ringkasan.laporan_penjualan(db, SENIN, SENIN - timedelta(days=1), ringkasan.Kelompok.hari)


# ----- GraphQL: akses -----

KUERI_DASHBOARD = """
query Dashboard {
  dashboard {
    tanggal omzet jumlahTransaksi jumlahNonTunai rataRataTransaksi dataSampai
    pembanding { omzet jumlahTransaksi }
    omzetHarian(hari: 7) { tanggal omzet }
    produkTerlaris(batas: 5) { produk { nama kategori } unit omzet }
    metodePembayaran { metode jumlahTransaksi }
    berisikoHabis { produk { nama } stok perkiraanTerjual selisih }
    rekomendasiBesok(batas: 4) { produk { nama } jumlah metode }
  }
}
"""


def gql(client, query, headers=None, variables=None, path="/graphql"):
    return client.post(path, json={"query": query, "variables": variables or {}}, headers=headers or {})


def test_graphql_tanpa_token_kasir_dan_token_rusak(client, kasir):
    tanpa = gql(client, "{ modelAktif { id } }").json()
    assert tanpa["errors"][0]["extensions"]["code"] == "UNAUTHENTICATED"
    ditolak = gql(client, "{ modelAktif { id } }", kasir["header"]).json()
    assert ditolak["errors"][0]["extensions"]["code"] == "FORBIDDEN"
    assert ditolak["errors"][0]["message"] == "Akses hanya untuk peran: pemilik"
    # Token rusak: HTTP 401 seperti REST, agar aplikasi me-refresh token.
    assert gql(client, "{ modelAktif { id } }", bearer("rusak")).status_code == 401


def test_graphql_akun_nonaktif_ditolak_403(client, pemilik, ubah_user):
    ubah_user(pemilik["user"].id, aktif=False)
    res = gql(client, "{ modelAktif { id } }", pemilik["header"])
    assert res.status_code == 403
    assert res.json()["detail"] == "Akun dinonaktifkan oleh admin"


def test_internal_graphql_butuh_token(client, internal_header):
    assert gql(client, "{ pengaturan { faktorPengaman } }", path="/internal/graphql").status_code == 403
    res = gql(client, "{ pengaturan { faktorPengaman hariTutup jamPelatihan } }", internal_header, path="/internal/graphql")
    assert res.json() == {"data": {"pengaturan": {"faktorPengaman": 0.5, "hariTutup": [], "jamPelatihan": "23:00"}}}


# ----- GraphQL: dashboard (US-28 KP 2, UAT-14) -----


def test_dashboard_satu_request_dan_sama_dengan_panel(client, pemilik, internal_header, jam_tetap, toko, buat_sesi):
    jam_tetap(w(SENIN, 8))
    with buat_sesi() as db:
        db.add(Prediksi(produk_id=toko["croissant"].id, tanggal=SENIN, nilai=30.0, simpangan_galat=2.0, metode=MetodePrediksi.model))
        db.add(Prediksi(produk_id=toko["baguette"].id, tanggal=SENIN + timedelta(days=1), nilai=9.2, simpangan_galat=1.0, metode=MetodePrediksi.seasonal_naive))
        db.commit()

    app_res = gql(client, KUERI_DASHBOARD, pemilik["header"]).json()
    panel_res = gql(client, KUERI_DASHBOARD, internal_header, path="/internal/graphql").json()
    assert "errors" not in app_res
    assert app_res == panel_res  # UAT-14: angka sama di aplikasi dan panel

    d = app_res["data"]["dashboard"]
    assert d["tanggal"] == "2026-12-14"
    assert (d["omzet"], d["jumlahTransaksi"], d["jumlahNonTunai"], d["rataRataTransaksi"]) == (95_000, 2, 1, 47_500)
    assert d["dataSampai"] == "2026-12-14T09:41:00"
    assert d["pembanding"] == {"omzet": 30_000, "jumlahTransaksi": 1}
    assert len(d["omzetHarian"]) == 7 and d["omzetHarian"][-1] == {"tanggal": "2026-12-14", "omzet": 95_000}
    assert d["produkTerlaris"][0] == {"produk": {"nama": "Croissant", "kategori": "Roti"}, "unit": 4, "omzet": 80_000}
    assert d["metodePembayaran"] == [
        {"metode": "tunai", "jumlahTransaksi": 1},
        {"metode": "non_tunai", "jumlahTransaksi": 1},
    ]
    # Profil Senin: semua penjualan pukul 9, jadi pukul 8 seluruh prediksi masih tersisa: 10 < 30.
    assert d["berisikoHabis"] == [{"produk": {"nama": "Croissant"}, "stok": 10, "perkiraanTerjual": 30, "selisih": -20}]
    assert d["rekomendasiBesok"] == [{"produk": {"nama": "Baguette"}, "jumlah": 10, "metode": "seasonal_naive"}]


def test_dashboard_tanggal_lain_tanpa_risiko(client, pemilik, jam_tetap, toko):
    jam_tetap(w(SENIN, 12))
    d = gql(client, '{ dashboard(tanggal: "2026-12-07") { omzet berisikoHabis { stok } } }', pemilik["header"]).json()
    assert d["data"]["dashboard"] == {"omzet": 30_000, "berisikoHabis": []}


# ----- GraphQL: prediksi dan model (US-20, US-23) -----


def test_grafik_prediksi_aktual_dan_tujuh_hari(client, pemilik, jam_tetap, buat_produk, buat_transaksi, buat_sesi):
    from decimal import Decimal

    from app.models import Pengaturan

    jam_tetap(w(SENIN, 9))
    p = buat_produk("Croissant", harga=20_000)
    lain = buat_produk("Baguette")
    buat_transaksi(w(SENIN - timedelta(days=1), 9), {p: 7})
    buat_transaksi(w(SENIN - timedelta(days=2), 9), {lain: 1})  # buka, croissant tidak laku
    with buat_sesi() as db:
        db.add(Pengaturan(id=1, faktor_pengaman=Decimal("0.5"), hari_tutup=[3]))
        mv = ModelVersi(status=StatusPelatihan.selesai, aktif=True, metrik={"per_produk_semua": {str(p.id): {"model": {"wape": 0.184}}}})
        db.add(mv)
        db.flush()
        for i in range(7):
            t = SENIN + timedelta(days=i)
            if t.isoweekday() != 3:
                db.add(Prediksi(produk_id=p.id, tanggal=t, nilai=57.6, simpangan_galat=7.2, metode=MetodePrediksi.model, model_versi_id=mv.id))
        db.commit()

    res = gql(
        client,
        "query P($id: Int!) { prediksi(produkId: $id) { produk { nama } metode wape aktual { tanggal unit } prediksi { tanggal nilai rekomendasi tutup } } }",
        pemilik["header"],
        {"id": p.id},
    ).json()
    g = res["data"]["prediksi"]
    assert (g["metode"], g["wape"]) == ("model", 0.184)
    assert len(g["aktual"]) == 28 and g["aktual"][0]["tanggal"] == "2026-11-16"
    assert g["aktual"][-1] == {"tanggal": "2026-12-13", "unit": 7}
    assert g["aktual"][-2] == {"tanggal": "2026-12-12", "unit": 0}  # buka, tidak laku
    assert g["aktual"][-3]["unit"] is None  # tutup (tidak ada transaksi)
    assert [h["rekomendasi"] for h in g["prediksi"]] == [62, 62, None, 62, 62, 62, 62]
    assert g["prediksi"][2] == {"tanggal": "2026-12-16", "nilai": None, "rekomendasi": None, "tutup": True}

    daftar = gql(client, "{ daftarPrediksi { produk { nama } metode total hari { nilai } } }", pemilik["header"]).json()
    assert daftar["data"]["daftarPrediksi"][0]["total"] == pytest.approx(57.6 * 6)

    model = gql(client, "{ modelAktif { versi aktif status } }", pemilik["header"]).json()
    assert model["data"]["modelAktif"] == {"versi": f"v{mv.id}", "aktif": True, "status": "selesai"}


def test_galat_input_dan_tidak_ditemukan(client, pemilik):
    tidak_ada = gql(client, "{ prediksi(produkId: 999) { metode } }", pemilik["header"]).json()
    assert tidak_ada["errors"][0]["extensions"]["code"] == "NOT_FOUND"
    salah = gql(client, '{ laporanPenjualan(mulai: "2026-12-14", sampai: "2026-12-01", kelompok: hari) { total { omzet } } }', pemilik["header"]).json()
    assert salah["errors"][0]["extensions"]["code"] == "BAD_USER_INPUT"
    assert salah["errors"][0]["message"] == "Tanggal akhir tidak boleh sebelum tanggal awal"


def test_laporan_lewat_graphql(client, pemilik, toko):
    res = gql(
        client,
        '{ laporanPenjualan(mulai: "2026-12-07", sampai: "2026-12-14", kelompok: minggu) { total { omzet unit } perPeriode { mulai omzet } perProduk { produk { nama } unit } }'
        ' penjualanPerJam(mulai: "2026-12-07", sampai: "2026-12-14") { hari jam rataRataUnit } }',
        pemilik["header"],
    ).json()["data"]
    assert res["laporanPenjualan"]["total"] == {"omzet": 125_000, "unit": 7}
    assert [p["mulai"] for p in res["laporanPenjualan"]["perPeriode"]] == ["2026-12-07", "2026-12-14"]
    assert {(s["hari"], s["jam"]) for s in res["penjualanPerJam"]} == {(1, 8), (1, 9)}


def test_pemilik_kedua_login_tetap_bisa(client, buat_user):
    buat_user("pemilik2@roti.test", Peran.pemilik)
    token = masuk(client, "pemilik2@roti.test").json()["access_token"]
    assert gql(client, "{ modelAktif { id } }", bearer(token)).json() == {"data": {"modelAktif": None}}


def test_laporan_omzet_di_atas_batas_int_graphql(client, internal_header, buat_produk, buat_transaksi):
    produk = buat_produk("Roti", harga=50_000)
    for i in range(3):
        buat_transaksi(w(SENIN - timedelta(days=i), 10), {produk: 20_000})
    data = gql(client, """
        { laporanPenjualan(mulai: "2026-01-01", sampai: "2026-12-31", kelompok: bulan) {
            total { omzet } perProduk { omzet } perPeriode { omzet }
        } }
    """, internal_header, path="/internal/graphql").json()
    assert "errors" not in data
    laporan = data["data"]["laporanPenjualan"]
    assert laporan["total"]["omzet"] == laporan["perProduk"][0]["omzet"] == 3_000_000_000
    assert laporan["perPeriode"][-1]["omzet"] == 3_000_000_000


def test_kartu_stok_pemilik_berurutan_dan_rentang_inklusif(client, pemilik, kasir, buat_produk, buat_sesi):
    from app.layanan.stok import PerubahanStok, terapkan

    p = buat_produk("Roti")
    with buat_sesi() as db:
        for i in range(3):
            perubahan = PerubahanStok(p.id, JenisPergerakan.produksi, 2, dicatat_oleh="Admin")
            terapkan(db, [perubahan], waktu=w(SENIN + timedelta(days=i), 13))
        db.commit()
    query = """query Kartu($id: Int!) {
        kartuStok(produkId: $id, mulai: "2026-12-15", sampai: "2026-12-16") { jenis jumlah saldo }
    }"""
    res = gql(client, query, pemilik["header"], {"id": p.id}).json()
    assert res["data"]["kartuStok"] == [
        {"jenis": "produksi", "jumlah": 2, "saldo": 4},
        {"jenis": "produksi", "jumlah": 2, "saldo": 6},
    ]
    res = gql(client, query, kasir["header"], {"id": p.id}).json()
    assert res["errors"][0]["extensions"]["code"] == "FORBIDDEN"
