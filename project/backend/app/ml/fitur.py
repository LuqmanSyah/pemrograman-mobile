"""Fitur LightGBM (PRD 5.5).

Semua fitur penjualan berjarak minimal 7 hari dari tanggal yang diprediksi,
sehingga ketujuh hari ke depan dapat diprediksi sekaligus tanpa memakai hasil
prediksi sebagai masukan, dan prediksi untuk tanggal t tidak pernah memakai
data setelah asal (t - 7 <= asal - 1 untuk horizon 1..7).
"""

import pandas as pd

FITUR_LAG = ["lag_7", "lag_14", "lag_21", "lag_28"]
FITUR_BERGERAK = ["rata_7", "rata_28", "std_28"]
FITUR_KALENDER = ["hari_minggu", "tanggal_bulan", "bulan", "minggu_tahun"]
FITUR_PRODUK = ["produk_id", "kategori_id", "harga"]
FITUR = FITUR_LAG + FITUR_BERGERAK + FITUR_KALENDER + FITUR_PRODUK
FITUR_KATEGORIKAL = ["produk_id", "kategori_id"]


def buat_fitur(y: pd.DataFrame, info_produk: pd.DataFrame) -> pd.DataFrame:
    """Tabel panjang satu baris per (tanggal, produk_id) berisi fitur dan
    target `y` (NaN untuk hari tutup atau tanggal yang belum terjadi).

    `y` boleh sudah diperpanjang dengan baris NaN untuk tanggal ke depan.
    `info_produk` berindeks produk_id dengan kolom kategori_id dan harga."""
    dasar = y.shift(7)  # statistik bergerak dihitung sampai t - 7
    lebar = {
        "lag_7": y.shift(7),
        "lag_14": y.shift(14),
        "lag_21": y.shift(21),
        "lag_28": y.shift(28),
        # rolling atas indeks kalender: hari tutup (NaN) tidak ikut dihitung.
        "rata_7": dasar.rolling(7, min_periods=1).mean(),
        "rata_28": dasar.rolling(28, min_periods=1).mean(),
        "std_28": dasar.rolling(28, min_periods=2).std(),
        "y": y,
    }
    panjang = pd.concat({k: v.stack(future_stack=True) for k, v in lebar.items()}, axis=1)
    panjang.index.names = ["tanggal", "produk_id"]
    df = panjang.reset_index()

    df["hari_minggu"] = df["tanggal"].dt.day_of_week
    df["tanggal_bulan"] = df["tanggal"].dt.day
    df["bulan"] = df["tanggal"].dt.month
    df["minggu_tahun"] = df["tanggal"].dt.isocalendar().week.astype(int)

    info = info_produk.reindex(y.columns)
    df["kategori_id"] = df["produk_id"].map(info["kategori_id"]).fillna(-1).astype(int)
    df["harga"] = df["produk_id"].map(info["harga"]).astype(float)

    # Kategori tetap (semua produk di deret), agar kode kategori LightGBM sama
    # antara saat pelatihan dan saat prediksi.
    df["produk_id"] = pd.Categorical(df["produk_id"], categories=list(y.columns))
    df["kategori_id"] = pd.Categorical(
        df["kategori_id"], categories=sorted(set(info["kategori_id"].fillna(-1).astype(int)))
    )
    return df


def baris_latih(fitur: pd.DataFrame, sebelum: pd.Timestamp, produk: list[int]) -> pd.DataFrame:
    """Baris untuk pelatihan: tanggal < `sebelum`, target ada, produk terpilih,
    dan sedikitnya satu data penjualan di jendela 28 hari fitur."""
    m = (
        (fitur["tanggal"] < sebelum)
        & fitur["y"].notna()
        & fitur["produk_id"].isin(produk)
        & fitur["rata_28"].notna()
    )
    return fitur.loc[m]
