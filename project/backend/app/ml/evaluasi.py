"""Evaluasi rolling origin dan metrik (PRD 5.3, 5.6)."""

from collections.abc import Callable, Iterable

import numpy as np
import pandas as pd

from . import HORIZON
from .fitur import baris_latih
from .model import latih, prediksi
from .pembanding import prediksi_pembanding

PEMBANDING = ["seasonal_naive", "rata_rata_7"]
METODE = ["model", *PEMBANDING]
TARGET_KS1 = 0.10  # WAPE model minimal 10% lebih rendah dari pembanding terbaik


def wape(aktual, pred) -> float:
    """Σ|aktual − prediksi| / Σ aktual."""
    return float(np.abs(np.asarray(aktual) - np.asarray(pred)).sum() / np.asarray(aktual).sum())


def mae(aktual, pred) -> float:
    return float(np.abs(np.asarray(aktual) - np.asarray(pred)).mean())


def bias(aktual, pred) -> float:
    """Σ(prediksi − aktual) / Σ aktual; positif berarti prediksi terlalu tinggi."""
    return float((np.asarray(pred) - np.asarray(aktual)).sum() / np.asarray(aktual).sum())


def metrik(hasil: pd.DataFrame, metode: Iterable[str] = METODE, by: str | None = None) -> pd.DataFrame:
    """WAPE, MAE, bias per metode (dan per kelompok `by` bila diberikan)."""
    baris = []
    kelompok = [(None, hasil)] if by is None else hasil.groupby(by, observed=True)
    for kunci, df in kelompok:
        for m in metode:
            d = df.loc[df[m].notna()]
            r = {
                "metode": m,
                "wape": wape(d["aktual"], d[m]),
                "mae": mae(d["aktual"], d[m]),
                "bias": bias(d["aktual"], d[m]),
                "n": len(d),
            }
            if by is not None:
                r[by] = kunci
            baris.append(r)
    idx = ["metode"] if by is None else [by, "metode"]
    return pd.DataFrame(baris).set_index(idx)


def rolling_origin(
    y: pd.DataFrame,
    fitur: pd.DataFrame,
    produk_model: list[int],
    mulai: pd.Timestamp,
    akhir: pd.Timestamp,
    parameter: dict,
    produk_dievaluasi: Iterable[int] | None = None,
    horizon: int = HORIZON,
    latih_ulang_setiap: int = 1,
    progres: Callable[[int, int], None] | None = None,
) -> pd.DataFrame:
    """Untuk setiap asal o di [mulai, akhir], prediksi tanggal o .. o+horizon-1
    (tidak melewati `akhir`) hanya dengan data sebelum o.

    Model dilatih ulang setiap `latih_ulang_setiap` asal (bawaan 1: setiap hari,
    sama dengan pelatihan malam hari di sistem). Kolom `model` hanya terisi
    untuk `produk_model`; produk lain hanya dievaluasi dengan pembanding.

    Mengembalikan satu baris per (asal, tanggal, produk_id) yang punya data
    aktual: kolom h (1..horizon), aktual, model, seasonal_naive, rata_rata_7."""
    produk_dievaluasi = list(produk_dievaluasi) if produk_dievaluasi is not None else list(y.columns)
    target = fitur.loc[fitur["y"].notna() & fitur["produk_id"].isin(produk_dievaluasi)]
    target_model = target["produk_id"].isin(produk_model)
    semua_asal = pd.date_range(mulai, akhir, freq="D")
    potongan = []
    model = None
    for i, asal in enumerate(semua_asal):
        if i % latih_ulang_setiap == 0:
            model = latih(baris_latih(fitur, asal, produk_model), parameter)
        sampai = min(asal + pd.Timedelta(days=horizon - 1), akhir)
        m = target["tanggal"].between(asal, sampai)
        d = target.loc[m, ["tanggal", "produk_id", "y"]].copy()
        d["model"] = np.nan
        pakai_model = target_model[m].to_numpy()
        d.loc[pakai_model, "model"] = prediksi(model, target.loc[m].loc[pakai_model])
        d["asal"] = asal
        potongan.append(d)
        if progres:
            progres(i + 1, len(semua_asal))
    hasil = pd.concat(potongan, ignore_index=True).rename(columns={"y": "aktual"})
    hasil["produk_id"] = hasil["produk_id"].astype(int)
    hasil["h"] = (hasil["tanggal"] - hasil["asal"]).dt.days + 1
    hasil = prediksi_pembanding(y, hasil)
    return hasil[["asal", "tanggal", "h", "produk_id", "aktual", *METODE]]


def cek_ks1(metrik_uji: pd.DataFrame) -> dict:
    """KS-1: WAPE model minimal 10% lebih rendah daripada pembanding terbaik."""
    w = metrik_uji["wape"]
    terbaik = w.loc[PEMBANDING].idxmin()
    perbaikan = 1 - w["model"] / w[terbaik]
    return {
        "wape_model": float(w["model"]),
        "pembanding_terbaik": terbaik,
        "wape_pembanding_terbaik": float(w[terbaik]),
        "perbaikan": float(perbaikan),
        "target": TARGET_KS1,
        "tercapai": bool(perbaikan >= TARGET_KS1),
    }
