"""Rekomendasi produksi (PRD 5.7) dan simulasi sisa/kurang KS-2 (PRD 5.8)."""

from collections.abc import Iterable

import numpy as np
import pandas as pd

from . import FAKTOR_PENGAMAN, HARI_VALIDASI
from .evaluasi import METODE, PEMBANDING

MIN_DATA_SIGMA = 7  # paling sedikit 7 galat untuk menghitung simpangan baku


def rekomendasi(prediksi, sigma, k: float = FAKTOR_PENGAMAN, stok_layak=0) -> np.ndarray:
    """R = max(0, ceil(ŷ + k·σ) − S). Untuk produk berumur simpan 1 hari, S = 0."""
    r = np.ceil(np.asarray(prediksi, float) + k * np.asarray(sigma, float)) - np.asarray(stok_layak)
    return np.maximum(0, r).astype(int)


def simpangan_galat(hasil: pd.DataFrame, metode: str, jendela: int = HARI_VALIDASI) -> pd.Series:
    """σ(i) berjalan: simpangan baku galat prediksi 1 hari ke depan (h = 1)
    produk i selama `jendela` hari kalender sebelum tanggal t (t tidak ikut).

    Di sistem, σ dihitung dari periode uji pelatihan terakhir (PRD 5.7). Pada
    simulasi dipakai jendela berjalan ini agar σ untuk hari t tidak memakai
    galat hari t atau sesudahnya. Hasil berindeks (tanggal, produk_id)."""
    h1 = hasil.loc[hasil["h"] == 1]
    galat = (h1["aktual"] - h1[metode]).to_numpy()
    lebar = pd.DataFrame(
        {"tanggal": h1["tanggal"], "produk_id": h1["produk_id"], "galat": galat}
    ).pivot(index="tanggal", columns="produk_id", values="galat")
    lebar = lebar.reindex(pd.date_range(lebar.index.min(), lebar.index.max(), freq="D"))
    sigma = lebar.rolling(f"{jendela}D", closed="left", min_periods=MIN_DATA_SIGMA).std()
    sigma.index.name = "tanggal"
    return sigma.stack(future_stack=True).rename(f"sigma_{metode}")


def simulasi_ks2(
    hasil: pd.DataFrame,
    mulai: pd.Timestamp,
    k: float = FAKTOR_PENGAMAN,
    metode: Iterable[str] = METODE,
    produk: Iterable[int] | None = None,
) -> pd.DataFrame:
    """Untuk setiap hari t >= `mulai`, produksi = rekomendasi dari prediksi
    yang dibuat pagi hari t (asal = t, h = 1) dengan σ berjalan. Lalu
    sisa = max(0, produksi − aktual) dan kurang = max(0, aktual − produksi).

    Semua produk yang dimodelkan berumur simpan 1 hari, jadi S = 0."""
    metode = list(metode)
    dasar = hasil.loc[(hasil["h"] == 1) & (hasil["tanggal"] >= mulai)]
    if produk is not None:
        dasar = dasar.loc[dasar["produk_id"].isin(list(produk))]
    sim = dasar[["tanggal", "produk_id", "aktual"]].set_index(["tanggal", "produk_id"])
    for m in metode:
        sigma = simpangan_galat(hasil, m).reindex(sim.index).fillna(0.0)
        pred = dasar.set_index(["tanggal", "produk_id"])[m]
        produksi = rekomendasi(pred.to_numpy(), sigma.to_numpy(), k)
        sim[f"produksi_{m}"] = produksi
        sim[f"sisa_{m}"] = np.maximum(0, produksi - sim["aktual"])
        sim[f"kurang_{m}"] = np.maximum(0, sim["aktual"] - produksi)
    return sim.reset_index()


def ringkas_ks2(sim: pd.DataFrame, harga: pd.Series, metode: Iterable[str] = METODE) -> pd.DataFrame:
    """Total unit dan rupiah sisa/kurang per metode. Rupiah = unit × harga jual
    produk (dataset tidak punya harga pokok)."""
    h = sim["produk_id"].map(harga).astype(float)
    baris = []
    for m in metode:
        sisa, kurang = sim[f"sisa_{m}"], sim[f"kurang_{m}"]
        baris.append(
            {
                "metode": m,
                "unit_produksi": int(sim[f"produksi_{m}"].sum()),
                "unit_sisa": int(sisa.sum()),
                "unit_kurang": int(kurang.sum()),
                "unit_total": int(sisa.sum() + kurang.sum()),
                "rp_sisa": int((sisa * h).sum()),
                "rp_kurang": int((kurang * h).sum()),
                "rp_total": int(((sisa + kurang) * h).sum()),
            }
        )
    return pd.DataFrame(baris).set_index("metode")


def cek_ks2(ringkasan: pd.DataFrame) -> dict:
    """KS-2: total unit sisa + kurang dengan model lebih rendah daripada
    dengan pembanding (dibandingkan dengan pembanding terbaik)."""
    total = ringkasan["unit_total"]
    terbaik = total.loc[PEMBANDING].idxmin()
    return {
        "unit_total_model": int(total["model"]),
        "pembanding_terbaik": terbaik,
        "unit_total_pembanding_terbaik": int(total[terbaik]),
        "pengurangan": float(1 - total["model"] / total[terbaik]),
        "rp_total_model": int(ringkasan.loc["model", "rp_total"]),
        "rp_total_pembanding_terbaik": int(ringkasan.loc[terbaik, "rp_total"]),
        "tercapai": bool(total["model"] < total[terbaik]),
    }
