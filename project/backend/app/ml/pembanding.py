"""Metode pembanding (PRD 5.4).

Kedua metode dihitung untuk pasangan (asal, tanggal): asal adalah hari ketika
prediksi dibuat, dengan data sampai sehari sebelumnya; tanggal adalah hari yang
diprediksi, asal <= tanggal <= asal + 6.
"""

import numpy as np
import pandas as pd


def rata_rata_7(y: pd.DataFrame) -> pd.DataFrame:
    """Nilai pada baris `asal`: rata-rata 7 hari buka terakhir sebelum `asal`.

    Dihitung per produk atas hari yang punya data saja (hari tutup dilewati),
    lalu diisi maju ke tanggal kalender dan digeser satu hari, sehingga nilai
    pada `asal` tidak memakai penjualan hari `asal` itu sendiri."""
    hasil = {}
    for p in y.columns:
        s = y[p].dropna()
        hasil[p] = s.rolling(7, min_periods=1).mean().reindex(y.index).ffill().shift(1)
    return pd.DataFrame(hasil, index=y.index).reindex(columns=y.columns)


def seasonal_naive(y: pd.DataFrame) -> pd.DataFrame:
    """Nilai pada baris `tanggal`: penjualan 7 hari sebelumnya (hari yang sama
    minggu lalu). Bila hari itu tutup, dipakai 14, 21, lalu 28 hari sebelumnya.
    Masih kosong (NaN) bila keempatnya tutup; pemanggil mengisinya dengan
    rata-rata 7 hari."""
    hasil = y.shift(7)
    for k in (14, 21, 28):
        hasil = hasil.fillna(y.shift(k))
    return hasil


def prediksi_pembanding(y: pd.DataFrame, pasangan: pd.DataFrame) -> pd.DataFrame:
    """Menambah kolom `seasonal_naive` dan `rata_rata_7` ke `pasangan`
    (kolom asal, tanggal, produk_id). `y` harus mencakup semua tanggal."""
    ma = rata_rata_7(y)
    sn = seasonal_naive(y)
    baris_asal = y.index.get_indexer(pasangan["asal"])
    baris_tgl = y.index.get_indexer(pasangan["tanggal"])
    kolom = y.columns.get_indexer(pasangan["produk_id"])
    if (baris_asal < 0).any() or (baris_tgl < 0).any() or (kolom < 0).any():
        raise ValueError("pasangan berisi tanggal atau produk di luar deret")
    hasil = pasangan.copy()
    hasil["rata_rata_7"] = ma.values[baris_asal, kolom]
    nilai_sn = sn.values[baris_tgl, kolom]
    hasil["seasonal_naive"] = np.where(np.isnan(nilai_sn), hasil["rata_rata_7"], nilai_sn)
    # Produk yang belum pernah terjual sebelum asal: prediksi 0.
    hasil[["rata_rata_7", "seasonal_naive"]] = hasil[["rata_rata_7", "seasonal_naive"]].fillna(0.0)
    return hasil
