"""Menjalankan evaluasi lengkap sesuai PRD 5.3 dan prediksi ke depan.

Dipakai notebook M2 dan, nanti, worker M5:

    hasil = evaluasi(penjualan, info_produk)
    hasil.ks1, hasil.ks2            # kesimpulan kriteria keberhasilan
    prediksi_ke_depan(...)          # model final dengan seluruh data (M5)
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import FAKTOR_PENGAMAN, HARI_UJI, HARI_VALIDASI, HORIZON
from .deret import buat_deret, perpanjang, produk_memenuhi_syarat, tanggal_ke_depan
from .evaluasi import PEMBANDING, cek_ks1, metrik, rolling_origin
from .fitur import baris_latih, buat_fitur
from .model import latih, pilih_parameter, prediksi
from .pembanding import prediksi_pembanding
from .simulasi import cek_ks2, ringkas_ks2, simulasi_ks2


@dataclass
class HasilEvaluasi:
    akhir_data: pd.Timestamp
    mulai_uji: pd.Timestamp
    mulai_validasi: pd.Timestamp
    y: pd.DataFrame
    produk_model: list[int]
    produk_dievaluasi: list[int]
    parameter: dict
    tabel_validasi: pd.DataFrame
    pembanding_sistem: str  # pembanding terbaik di validasi, untuk produk non-model
    hasil: pd.DataFrame  # rolling origin, asal di periode validasi dan uji
    metrik_uji: pd.DataFrame  # produk yang dimodelkan
    metrik_sistem: pd.DataFrame  # semua produk, model + pembanding
    ks1: dict
    simulasi: pd.DataFrame
    ringkasan_ks2: pd.DataFrame
    ks2: dict
    faktor_pengaman: float = FAKTOR_PENGAMAN
    catatan: list[str] = field(default_factory=list)

    @property
    def uji(self) -> pd.DataFrame:
        return self.hasil.loc[self.hasil["asal"] >= self.mulai_uji]

    def ke_json(self) -> dict:
        """Ringkasan untuk kolom model_versi.metrik (M5)."""
        per_produk = metrik(self.uji.loc[self.uji["produk_id"].isin(self.produk_model)], by="produk_id")
        return {
            "periode_uji": [str(self.mulai_uji.date()), str(self.akhir_data.date())],
            "keseluruhan": self.metrik_uji.round(4).to_dict(orient="index"),
            "sistem": self.metrik_sistem.round(4).to_dict(orient="index"),
            "per_produk": {
                int(p): d.droplevel(0).round(4).to_dict(orient="index")
                for p, d in per_produk.groupby(level=0)
            },
            "ks1": self.ks1,
            "ks2": {**self.ks2, "k": self.faktor_pengaman,
                    "ringkasan": self.ringkasan_ks2.to_dict(orient="index")},
        }


def evaluasi(
    penjualan: pd.DataFrame,
    info_produk: pd.DataFrame,
    k: float = FAKTOR_PENGAMAN,
    latih_ulang_setiap: int = 1,
    progres: Callable[[int, int], None] | None = None,
) -> HasilEvaluasi:
    """PRD 5.3: uji = 56 hari terakhir, validasi = 28 hari sebelumnya untuk
    memilih parameter. Rolling origin dijalankan sejak awal validasi agar σ
    berjalan untuk simulasi KS-2 sudah tersedia di hari pertama uji."""
    aktif = info_produk.index[info_produk["aktif"].astype(bool)]
    y = buat_deret(penjualan.loc[penjualan["produk_id"].isin(aktif)])
    akhir = y.index.max()
    mulai_uji = akhir - pd.Timedelta(days=HARI_UJI - 1)
    mulai_val = mulai_uji - pd.Timedelta(days=HARI_VALIDASI)

    # Produk dimodelkan ditentukan dengan data sebelum periode uji saja.
    produk_model = produk_memenuhi_syarat(y, sebelum=mulai_uji)
    fitur = buat_fitur(y, info_produk)
    parameter, tabel_val = pilih_parameter(
        fitur, produk_model, mulai_val, mulai_uji - pd.Timedelta(days=1)
    )
    produk_dievaluasi = [int(p) for p in y.columns]
    hasil = rolling_origin(
        y, fitur, produk_model, mulai_val, akhir, parameter,
        produk_dievaluasi=produk_dievaluasi,
        latih_ulang_setiap=latih_ulang_setiap,
        progres=progres,
    )

    # Pembanding terbaik dipilih di periode validasi (tanpa melihat data uji),
    # lalu dipakai untuk produk yang tidak memenuhi syarat model.
    val = hasil.loc[hasil["asal"] < mulai_uji]
    pembanding_sistem = metrik(val, PEMBANDING)["wape"].idxmin()
    hasil["sistem"] = np.where(
        hasil["produk_id"].isin(produk_model), hasil["model"], hasil[pembanding_sistem]
    )

    uji = hasil.loc[hasil["asal"] >= mulai_uji]
    uji_model = uji.loc[uji["produk_id"].isin(produk_model)]
    metrik_uji = metrik(uji_model)
    metrik_sistem = metrik(uji, ["sistem", *PEMBANDING])

    sim = simulasi_ks2(hasil, mulai_uji, k, produk=produk_model)
    ringkasan = ringkas_ks2(sim, info_produk["harga"])

    return HasilEvaluasi(
        akhir_data=akhir,
        mulai_uji=mulai_uji,
        mulai_validasi=mulai_val,
        y=y,
        produk_model=produk_model,
        produk_dievaluasi=produk_dievaluasi,
        parameter=parameter,
        tabel_validasi=tabel_val,
        pembanding_sistem=pembanding_sistem,
        hasil=hasil,
        metrik_uji=metrik_uji,
        metrik_sistem=metrik_sistem,
        ks1=cek_ks1(metrik_uji),
        simulasi=sim,
        ringkasan_ks2=ringkasan,
        ks2=cek_ks2(ringkasan),
        faktor_pengaman=k,
    )


def prediksi_ke_depan(
    penjualan: pd.DataFrame,
    info_produk: pd.DataFrame,
    parameter: dict,
    pembanding: str = "seasonal_naive",
    hari_tutup: Iterable[int] = (),
    horizon: int = HORIZON,
) -> tuple[pd.DataFrame, object]:
    """Melatih model final dengan seluruh data (PRD 5.3, langkah terakhir)
    lalu memprediksi `horizon` hari setelah data terakhir, tanpa hari tutup
    mingguan. Produk aktif yang tidak memenuhi syarat memakai `pembanding`.

    Mengembalikan (tabel tanggal, produk_id, nilai, metode; model)."""
    aktif = info_produk.index[info_produk["aktif"].astype(bool)]
    y = buat_deret(penjualan.loc[penjualan["produk_id"].isin(aktif)])
    akhir = y.index.max()
    produk_model = produk_memenuhi_syarat(y)
    tanggal = tanggal_ke_depan(akhir, hari_tutup, horizon)
    y_panjang = perpanjang(y, akhir + pd.Timedelta(days=horizon))
    fitur = buat_fitur(y_panjang, info_produk)
    model = latih(baris_latih(fitur, akhir + pd.Timedelta(days=1), produk_model), parameter)

    target = fitur.loc[fitur["tanggal"].isin(tanggal), ["tanggal", "produk_id"]].copy()
    target["produk_id"] = target["produk_id"].astype(int)
    target["asal"] = akhir + pd.Timedelta(days=1)
    target = prediksi_pembanding(y_panjang, target)  # indeks baris tetap sama dengan fitur
    pakai_model = target["produk_id"].isin(produk_model)
    target["nilai"] = target[pembanding]
    target["metode"] = pembanding
    target.loc[pakai_model, "nilai"] = prediksi(model, fitur.loc[target.index[pakai_model]])
    target.loc[pakai_model, "metode"] = "model"
    return target[["tanggal", "produk_id", "nilai", "metode"]].reset_index(drop=True), model
