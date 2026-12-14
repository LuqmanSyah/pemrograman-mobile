"""Tes modul prediksi app/ml (PRD bagian 5)."""

import json
from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select

from app.ml import deret, evaluasi, fitur, pembanding, pipeline, simulasi
from app.ml.data import muat_hari_tutup, muat_penjualan, muat_produk
from app.models import (
    MetodeBayar,
    Pengaturan,
    StatusTransaksi,
    Transaksi,
    TransaksiItem,
)
from scripts.impor_dataset import impor
from tests.test_impor import CSV_CONTOH

PARAM_KECIL = {"objective": "poisson", "num_leaves": 7, "n_estimators": 30}


def _penjualan_sintetis(hari: int = 210, seed: int = 1) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tiga produk dengan pola mingguan; toko tutup setiap Rabu di 10 minggu
    pertama. Produk 3 baru dijual mulai hari ke-30 dan jarang laku."""
    rng = np.random.default_rng(seed)
    tanggal = pd.date_range("2025-01-06", periods=hari, freq="D")  # Senin
    pola = np.array([1.0, 0.9, 0.8, 1.0, 1.2, 1.8, 1.5])
    baris = []
    for i, t in enumerate(tanggal):
        if t.day_of_week == 2 and i < 70:
            continue  # Rabu tutup
        mult = pola[t.day_of_week]
        baris.append((t, 1, rng.poisson(40 * mult)))
        baris.append((t, 2, rng.poisson(8 * mult)))
        if i >= 30 and rng.random() < 0.2:
            baris.append((t, 3, 1))
    df = pd.DataFrame(baris, columns=["tanggal", "produk_id", "jumlah"])
    df = df.loc[df["jumlah"] > 0].astype({"jumlah": float})
    info = pd.DataFrame(
        {
            "nama": ["Baguette", "Croissant", "Kue musiman"],
            "kategori_id": [1, 1, 2],
            "harga": [15_500, 20_500, 50_000],
            "umur_simpan_hari": [1, 1, 1],
            "aktif": [True, True, True],
        },
        index=pd.Index([1, 2, 3], name="produk_id"),
    )
    return df, info


@pytest.fixture(scope="module")
def sintetis():
    return _penjualan_sintetis()


# --- deret.py --------------------------------------------------------------


def test_deret_isi_nol_hari_buka_dan_nan_hari_tutup(sintetis):
    penjualan, _ = sintetis
    y = deret.buat_deret(penjualan)
    assert y.index.is_monotonic_increasing
    assert (y.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all()
    rabu_tutup = pd.Timestamp("2025-01-08")
    assert y.loc[rabu_tutup].isna().all()
    assert not deret.hari_buka(y)[rabu_tutup]
    # Produk 3: NaN sebelum hari pertama terjual, 0 pada hari buka sesudahnya.
    mulai_3 = penjualan.loc[penjualan["produk_id"] == 3, "tanggal"].min()
    assert y.loc[: mulai_3 - pd.Timedelta(days=1), 3].isna().all()
    setelah = y.loc[mulai_3:, 3]
    buka = deret.hari_buka(y).loc[mulai_3:]
    assert setelah[buka].notna().all()
    assert (setelah[buka] == 0).any()


def test_produk_memenuhi_syarat(sintetis):
    penjualan, info = sintetis
    y = deret.buat_deret(penjualan)
    assert deret.produk_memenuhi_syarat(y) == [1, 2]  # produk 3 hanya ~20% hari
    assert deret.produk_memenuhi_syarat(y, ambang=0.1) == [1, 2, 3]
    assert deret.produk_memenuhi_syarat(y, produk_aktif=[2, 3]) == [2]


def test_tanggal_ke_depan_tanpa_hari_tutup():
    akhir = pd.Timestamp("2026-12-11")  # Jumat
    t = deret.tanggal_ke_depan(akhir, hari_tutup=[3])
    assert len(t) == 6
    assert t[0] == pd.Timestamp("2026-12-12")
    assert pd.Timestamp("2026-12-16") not in t  # Rabu
    assert len(deret.tanggal_ke_depan(akhir)) == 7


# --- pembanding.py ---------------------------------------------------------


def _y_kecil() -> pd.DataFrame:
    idx = pd.date_range("2025-03-03", periods=21, freq="D", name="tanggal")
    nilai = np.arange(1, 22, dtype=float)
    nilai[9] = np.nan  # hari ke-10 tutup (Rabu 2025-03-12)
    return pd.DataFrame({1: nilai}, index=idx)


def test_seasonal_naive_hari_sama_minggu_lalu_dengan_cadangan():
    y = _y_kecil()
    sn = pembanding.seasonal_naive(y)
    assert sn.loc["2025-03-17", 1] == y.loc["2025-03-10", 1]
    # 2025-03-19: 7 hari sebelumnya (03-12) tutup, jadi pakai 14 hari sebelumnya.
    assert sn.loc["2025-03-19", 1] == y.loc["2025-03-05", 1]


def test_rata_rata_7_hari_buka_sebelum_asal():
    y = _y_kecil()
    ma = pembanding.rata_rata_7(y)
    asal = pd.Timestamp("2025-03-14")
    sebelum = y.loc[: asal - pd.Timedelta(days=1), 1].dropna().iloc[-7:]
    assert ma.loc[asal, 1] == pytest.approx(sebelum.mean())
    assert 10 not in sebelum.values  # hari tutup dilewati, bukan dihitung 0


# --- fitur.py --------------------------------------------------------------


def test_fitur_tidak_memakai_data_6_hari_terakhir(sintetis):
    """Fitur untuk tanggal t hanya bergantung pada data <= t - 7."""
    penjualan, info = sintetis
    y = deret.buat_deret(penjualan)
    t = pd.Timestamp("2025-05-01")
    asli = fitur.buat_fitur(y, info)
    y2 = y.copy()
    y2.loc[t - pd.Timedelta(days=6) :] = y2.loc[t - pd.Timedelta(days=6) :] * 3 + 5
    ubah = fitur.buat_fitur(y2, info)
    kolom = fitur.FITUR_LAG + fitur.FITUR_BERGERAK
    a = asli.loc[asli["tanggal"] == t, kolom].to_numpy()
    b = ubah.loc[ubah["tanggal"] == t, kolom].to_numpy()
    np.testing.assert_allclose(a, b, equal_nan=True)
    baris = asli.loc[(asli["tanggal"] == t) & (asli["produk_id"] == 1)].iloc[0]
    assert baris["lag_7"] == y.loc[t - pd.Timedelta(days=7), 1]
    assert baris["hari_minggu"] == t.day_of_week
    assert baris["harga"] == 15_500


# --- evaluasi.py -----------------------------------------------------------


def test_metrik_wape_mae_bias():
    aktual = np.array([10, 0, 5])
    pred = np.array([8, 1, 5])
    assert evaluasi.wape(aktual, pred) == pytest.approx(3 / 15)
    assert evaluasi.mae(aktual, pred) == pytest.approx(1.0)
    assert evaluasi.bias(aktual, pred) == pytest.approx(-1 / 15)


def test_rolling_origin_tanpa_kebocoran_data(sintetis):
    """Prediksi dari asal o tidak berubah bila data pada/sesudah o diubah."""
    penjualan, info = sintetis
    y = deret.buat_deret(penjualan)
    asal = pd.Timestamp("2025-06-02")
    akhir = asal + pd.Timedelta(days=6)

    def jalankan(yy):
        f = fitur.buat_fitur(yy, info)
        return evaluasi.rolling_origin(yy, f, [1, 2], asal, asal, PARAM_KECIL)

    h1 = jalankan(y.loc[:akhir])
    y2 = y.loc[:akhir].copy()
    y2.loc[asal:] = y2.loc[asal:] + 100
    h2 = jalankan(y2)
    assert h1["h"].between(1, 7).all()
    assert set(h1["produk_id"]) == {1, 2, 3}
    assert h1.loc[h1["produk_id"] == 3, "model"].isna().all()  # bukan produk model
    for m in evaluasi.METODE:
        np.testing.assert_allclose(h1[m], h2[m])
    assert not np.allclose(h1["aktual"], h2["aktual"])


def test_cek_ks1():
    m = pd.DataFrame(
        {"wape": [0.25, 0.36, 0.40]}, index=pd.Index(evaluasi.METODE, name="metode")
    )
    hasil = evaluasi.cek_ks1(m)
    assert hasil["pembanding_terbaik"] == "seasonal_naive"
    assert hasil["perbaikan"] == pytest.approx(1 - 0.25 / 0.36)
    assert hasil["tercapai"]
    m.loc["model", "wape"] = 0.34
    assert not evaluasi.cek_ks1(m)["tercapai"]


# --- simulasi.py -----------------------------------------------------------


def test_rumus_rekomendasi():
    # ceil(10,2 + 0,5 x 4) = 13
    assert simulasi.rekomendasi([10.2], [4.0], 0.5).tolist() == [13]
    assert simulasi.rekomendasi([10.2], [4.0], 0.5, stok_layak=5).tolist() == [8]
    assert simulasi.rekomendasi([1.0], [0.0], 0.5, stok_layak=9).tolist() == [0]


def test_simulasi_sisa_dan_kurang():
    tanggal = pd.date_range("2025-01-01", periods=10, freq="D")
    hasil = pd.DataFrame(
        {
            "asal": tanggal,
            "tanggal": tanggal,
            "h": 1,
            "produk_id": 1,
            "aktual": [10.0] * 10,
            "model": [10.0] * 9 + [8.0],
            "seasonal_naive": [12.0] * 10,
            "rata_rata_7": [7.0] * 10,
        }
    )
    sim = simulasi.simulasi_ks2(hasil, tanggal[-1], k=0.5)
    assert len(sim) == 1
    r = sim.iloc[0]
    # Galat model 9 hari sebelumnya selalu 0, jadi σ = 0 dan produksi = ceil(8) = 8.
    assert (r["produksi_model"], r["sisa_model"], r["kurang_model"]) == (8, 0, 2)
    assert (r["produksi_seasonal_naive"], r["sisa_seasonal_naive"]) == (12, 2)
    assert r["kurang_rata_rata_7"] == 3
    ringkas = simulasi.ringkas_ks2(sim, pd.Series({1: 1000}))
    assert ringkas.loc["model", "rp_kurang"] == 2000
    ks2 = simulasi.cek_ks2(ringkas)
    assert ks2["pembanding_terbaik"] == "seasonal_naive"
    assert not ks2["tercapai"]  # 2 unit, sama dengan pembanding terbaik


# --- pipeline.py -----------------------------------------------------------


def test_evaluasi_lengkap_dan_prediksi_ke_depan(sintetis):
    penjualan, info = sintetis
    h = pipeline.evaluasi(penjualan, info, latih_ulang_setiap=14)
    assert h.produk_model == [1, 2]
    assert (h.akhir_data - h.mulai_uji).days == 55
    assert (h.mulai_uji - h.mulai_validasi).days == 28
    assert h.parameter["objective"] in {"poisson", "tweedie"}
    assert set(h.metrik_uji.index) == set(evaluasi.METODE)
    assert h.uji["asal"].min() == h.mulai_uji
    assert {"tercapai", "perbaikan"} <= set(h.ks1)
    assert {"tercapai", "unit_total_model"} <= set(h.ks2)
    # Pola mingguan yang jelas: model harus lebih baik dari rata-rata 7 hari.
    assert h.metrik_uji.loc["model", "wape"] < h.metrik_uji.loc["rata_rata_7", "wape"]
    json.dumps(h.ke_json())  # bisa disimpan ke kolom JSON model_versi.metrik

    ke_depan, _ = pipeline.prediksi_ke_depan(
        penjualan, info, h.parameter, h.pembanding_sistem, hari_tutup=[3]
    )
    assert (ke_depan["tanggal"].dt.day_of_week != 2).all()
    assert ke_depan["tanggal"].min() == h.akhir_data + pd.Timedelta(days=1)
    assert set(ke_depan.loc[ke_depan["produk_id"] == 3, "metode"]) == {h.pembanding_sistem}
    assert set(ke_depan.loc[ke_depan["produk_id"] != 3, "metode"]) == {"model"}
    assert (ke_depan["nilai"] >= 0).all()


# --- data.py ---------------------------------------------------------------


def test_muat_data_dari_database(buat_sesi, tmp_path):
    csv = tmp_path / "contoh.csv"
    csv.write_text(CSV_CONTOH, encoding="utf-8")
    with buat_sesi() as db:
        impor(db, csv, date(2026, 12, 13))
        # Transaksi gagal tidak ikut dihitung.
        kasir_id = db.scalar(select(Transaksi.kasir_id))
        gagal = Transaksi(
            nomor="TRX-GAGAL", kasir_id=kasir_id, waktu=datetime(2026, 12, 11, 12),
            total=15_500, metode=MetodeBayar.non_tunai, status=StatusTransaksi.gagal,
        )
        gagal.item = [TransaksiItem(produk_id=1, jumlah=99, harga=15_500, subtotal=15_500)]
        db.add(gagal)
        db.get(Pengaturan, 1) or db.add(Pengaturan(id=1, hari_tutup=[3]))
        db.commit()
        bind = db.get_bind()

    penjualan = muat_penjualan(bind)
    produk = muat_produk(bind)
    nama = produk["nama"].to_dict()
    tabel = {
        (str(r.tanggal.date()), nama[r.produk_id]): r.jumlah for r in penjualan.itertuples()
    }
    assert tabel == {
        ("2026-12-10", "BAGUETTE"): 3,
        ("2026-12-10", "PAIN AU CHOCOLAT"): 5,
        ("2026-12-11", "BAGUETTE"): 1,
    }
    assert list(produk.columns) == ["nama", "kategori_id", "harga", "umur_simpan_hari", "aktif"]
    assert muat_hari_tutup(bind) == [3]


def test_produk_aktif_baru_tetap_mendapat_tujuh_prediksi_pembanding(sintetis):
    penjualan, info = sintetis
    info = info.copy()
    info.loc[4] = ["Baru", 1, 10_000, 1, True]
    info.loc[3, "aktif"] = False
    tabel, _ = pipeline.prediksi_ke_depan(penjualan, info, PARAM_KECIL)
    baru = tabel.loc[tabel["produk_id"] == 4]
    assert len(baru) == 7 and set(baru["nilai"]) == {0}
    assert set(baru["metode"]) == {"seasonal_naive"}
    assert 3 not in set(tabel["produk_id"])
