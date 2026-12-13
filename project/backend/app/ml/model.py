"""Model utama LightGBM: satu model global untuk semua produk yang memenuhi
syarat (PRD 5.5)."""

from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

from .fitur import FITUR, baris_latih

PARAMETER_DASAR = {
    "learning_rate": 0.03,
    "min_child_samples": 20,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    "random_state": 42,
    "verbose": -1,
}

# Kandidat yang dibandingkan pada data validasi (PRD 5.5: fungsi galat Poisson
# atau Tweedie dipilih berdasarkan hasil validasi).
KANDIDAT = [
    {"objective": obj, **tw, "num_leaves": daun}
    for obj, tw in [
        ("poisson", {}),
        ("tweedie", {"tweedie_variance_power": 1.2}),
        ("tweedie", {"tweedie_variance_power": 1.5}),
    ]
    for daun in (15, 31)
]

POHON_MAKS = 3000
SABAR = 100  # early stopping: berhenti bila 100 pohon berturut-turut tidak membaik


def latih(baris: pd.DataFrame, parameter: dict) -> lgb.LGBMRegressor:
    model = lgb.LGBMRegressor(**{**PARAMETER_DASAR, **parameter})
    model.fit(baris[FITUR], baris["y"])
    return model


def prediksi(model: lgb.LGBMRegressor, baris: pd.DataFrame) -> np.ndarray:
    if baris.empty:
        return np.empty(0)
    return np.clip(model.predict(baris[FITUR]), 0, None)


def _wape(aktual, pred) -> float:
    return float(np.abs(aktual - pred).sum() / aktual.sum())


def pilih_parameter(
    fitur: pd.DataFrame,
    produk: list[int],
    mulai_validasi: pd.Timestamp,
    akhir_validasi: pd.Timestamp,
) -> tuple[dict, pd.DataFrame]:
    """Melatih setiap kandidat dengan data sebelum `mulai_validasi`, memilih
    jumlah pohon dengan early stopping, lalu memilih kandidat dengan WAPE
    validasi terkecil. Mengembalikan (parameter terpilih, tabel hasil)."""
    latih_df = baris_latih(fitur, mulai_validasi, produk)
    val = fitur.loc[
        fitur["tanggal"].between(mulai_validasi, akhir_validasi)
        & fitur["y"].notna()
        & fitur["produk_id"].isin(produk)
    ]
    baris = []
    for kandidat in KANDIDAT:
        model = lgb.LGBMRegressor(
            **{**PARAMETER_DASAR, **kandidat, "n_estimators": POHON_MAKS, "metric": "l1"}
        )
        model.fit(
            latih_df[FITUR],
            latih_df["y"],
            eval_X=(val[FITUR],),
            eval_y=(val["y"],),
            callbacks=[lgb.early_stopping(SABAR, verbose=False)],
        )
        pohon = int(model.best_iteration_ or POHON_MAKS)
        pred = np.clip(model.predict(val[FITUR], num_iteration=pohon), 0, None)
        baris.append({**kandidat, "n_estimators": pohon, "wape_validasi": _wape(val["y"], pred)})
    tabel = pd.DataFrame(baris).sort_values("wape_validasi").reset_index(drop=True)
    terbaik = tabel.iloc[0].to_dict()
    parameter = {k: terbaik[k] for k in ("objective", "num_leaves", "n_estimators")}
    if terbaik["objective"] == "tweedie":
        parameter["tweedie_variance_power"] = float(terbaik["tweedie_variance_power"])
    parameter["num_leaves"] = int(parameter["num_leaves"])
    parameter["n_estimators"] = int(parameter["n_estimators"])
    return parameter, tabel


def simpan(path: Path, model: lgb.LGBMRegressor, **meta) -> None:
    """Menyimpan model beserta metadata (daftar fitur, produk, parameter)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "fitur": FITUR, **meta}, path)


def muat(path: Path) -> dict:
    return joblib.load(path)
