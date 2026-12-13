"""Deret harian per produk dan aturan produk yang dimodelkan (PRD 5.1, 5.2).

Bentuk utama di seluruh modul adalah `Y`: DataFrame lebar dengan indeks
tanggal kalender yang lengkap (tanpa lompatan) dan satu kolom per produk_id.

- Hari buka = hari dengan sedikitnya satu transaksi lunas.
- Pada hari buka, produk yang tidak terjual bernilai 0, mulai dari hari
  pertama produk itu terjual.
- Hari tutup (tidak ada transaksi sama sekali) dan hari sebelum produk mulai
  dijual bernilai NaN, sehingga tidak dipakai untuk pelatihan maupun evaluasi.

Indeks kalender (bukan hanya hari buka) membuat "7 hari sebelumnya" selalu
jatuh pada hari yang sama dalam seminggu.
"""

from collections.abc import Iterable

import numpy as np
import pandas as pd

from . import AMBANG_SYARAT, HORIZON, MINGGU_SYARAT


def buat_deret(penjualan: pd.DataFrame, produk: Iterable[int] | None = None) -> pd.DataFrame:
    """Dari kolom tanggal, produk_id, jumlah menjadi deret lebar `Y`."""
    lebar = penjualan.pivot_table(
        index="tanggal", columns="produk_id", values="jumlah", aggfunc="sum"
    )
    if produk is not None:
        lebar = lebar.reindex(columns=sorted(set(produk)))
    hari_buka = lebar.index
    kalender = pd.date_range(hari_buka.min(), hari_buka.max(), freq="D", name="tanggal")
    y = lebar.reindex(kalender)
    buka = kalender.isin(hari_buka)
    mulai = y.notna().idxmax()  # hari pertama setiap produk terjual
    sudah_dijual = kalender.values[:, None] >= mulai.values[None, :]
    nol = buka[:, None] & sudah_dijual & y.isna().values
    y = y.mask(nol, 0.0)
    y.columns.name = "produk_id"
    return y.astype(float)


def hari_buka(y: pd.DataFrame) -> pd.Series:
    """True untuk tanggal yang punya data penjualan."""
    return y.notna().any(axis=1)


def produk_memenuhi_syarat(
    y: pd.DataFrame,
    sebelum: pd.Timestamp | None = None,
    minggu: int = MINGGU_SYARAT,
    ambang: float = AMBANG_SYARAT,
    produk_aktif: Iterable[int] | None = None,
) -> list[int]:
    """Produk yang terjual pada >= `ambang` hari buka dalam `minggu` minggu
    sebelum tanggal `sebelum` (bawaan: setelah tanggal terakhir data)."""
    sebelum = sebelum or (y.index.max() + pd.Timedelta(days=1))
    jendela = y.loc[(y.index >= sebelum - pd.Timedelta(weeks=minggu)) & (y.index < sebelum)]
    jendela = jendela.loc[hari_buka(jendela)]
    if jendela.empty:
        return []
    porsi = (jendela.fillna(0) > 0).mean()
    terpilih = porsi[porsi >= ambang].index
    if produk_aktif is not None:
        terpilih = terpilih.intersection(list(produk_aktif))
    return sorted(int(p) for p in terpilih)


def perpanjang(y: pd.DataFrame, sampai: pd.Timestamp) -> pd.DataFrame:
    """Menambah baris NaN sampai tanggal `sampai`, untuk tanggal yang akan diprediksi."""
    if sampai <= y.index.max():
        return y
    kalender = pd.date_range(y.index.min(), sampai, freq="D", name="tanggal")
    return y.reindex(kalender)


def tanggal_ke_depan(
    akhir_data: pd.Timestamp, hari_tutup: Iterable[int] = (), horizon: int = HORIZON
) -> pd.DatetimeIndex:
    """Tanggal yang diprediksi: `horizon` hari kalender setelah data terakhir,
    tanpa hari tutup mingguan dari pengaturan (nomor hari ISO, PRD 5.1)."""
    tanggal = pd.date_range(akhir_data + pd.Timedelta(days=1), periods=horizon, freq="D")
    tutup = set(hari_tutup)
    return tanggal[~np.isin(tanggal.isocalendar().day.values, list(tutup))]
