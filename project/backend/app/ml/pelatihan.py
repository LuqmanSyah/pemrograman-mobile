"""Satu pelatihan lengkap untuk satu baris `model_versi` (US-24, DESAIN-TEKNIS 6.4).

Dipanggil worker setelah baris diambil dari antrean (status `berjalan`):

1. Tentukan batas data: hari ini belum selesai sampai toko tutup menurut
   profil jam, jadi data latih hanya memakai tanggal sebelum batas itu.
2. Ambil data latih tanpa transaksi uji, catat jumlah yang tersaring.
3. Evaluasi PRD 5.3 (`pipeline.evaluasi`): parameter, rolling origin,
   metrik, simulasi KS-2.
4. Latih model final dengan seluruh data, simpan berkas joblib.
5. Aktifkan model bila WAPE-nya tidak lebih buruk dari pembanding terbaik;
   bila lebih buruk, model lama tetap aktif dan alasannya dicatat.
6. Hitung prediksi 7 hari mulai batas data dengan model yang aktif, lalu
   timpa tabel `prediksi` untuk tanggal itu ke depan.

Langkah 5 dan 6 ditulis dalam satu transaksi basis data, sehingga layar
tidak pernah melihat model baru dengan prediksi lama atau sebaliknya.
"""

import logging
import time as jam_dinding
from datetime import date, datetime
from pathlib import Path

import pandas as pd
from sqlalchemy import delete, or_, update
from sqlalchemy.dialects.mysql import insert as insert_mysql
from sqlalchemy.dialects.sqlite import insert as insert_sqlite
from sqlalchemy.orm import Session

from ..config import settings
from ..layanan import data_latih, profil_jam
from ..models import (
    MetodePrediksi,
    ModelVersi,
    Pengaturan,
    Prediksi,
    StatusPelatihan,
)
from . import FAKTOR_PENGAMAN, HARI_UJI, HARI_VALIDASI
from .data import muat_penjualan, muat_produk
from .deret import buat_deret, hari_buka, produk_memenuhi_syarat
from .fitur import FITUR
from .model import muat, simpan
from .pipeline import HasilEvaluasi, evaluasi, json_aman, prediksi_ke_depan

log = logging.getLogger(__name__)

# Rolling origin butuh 56 hari uji + 28 hari validasi, dan fitur butuh
# 28 hari sebelum itu.
HARI_BUKA_MINIMAL = HARI_UJI + HARI_VALIDASI + 28

NAMA_METODE = {
    "model": "LightGBM",
    "seasonal_naive": "seasonal naive",
    "rata_rata_7": "rata-rata 7 hari",
}


class DataBelumCukup(ValueError):
    pass


def _persen(x: float) -> str:
    return f"{x * 100:.1f}".replace(".", ",") + "%"


def path_artifact(model_versi_id: int, folder: str | Path | None = None) -> Path:
    return Path(folder or settings.artifacts_dir) / f"model_v{model_versi_id}.joblib"


def jalankan(
    db: Session,
    mv: ModelVersi,
    sekarang: datetime | None = None,
    *,
    folder_artifacts: str | Path | None = None,
    mulai_aplikasi: date | None = None,
    latih_ulang_setiap: int = 1,
) -> ModelVersi:
    """Melatih `mv` (berstatus berjalan) sampai selesai atau gagal. Galat
    apa pun dicatat di `mv.catatan` dengan status `gagal`."""
    sekarang = sekarang or datetime.now().replace(microsecond=0)
    mulai_aplikasi = mulai_aplikasi if mulai_aplikasi is not None else settings.data_latih_aplikasi_mulai
    t0 = jam_dinding.monotonic()
    try:
        _latih(db, mv, sekarang, Path(folder_artifacts or settings.artifacts_dir), mulai_aplikasi, latih_ulang_setiap, t0)
    except Exception as e:
        db.rollback()
        log.exception("Pelatihan %s gagal", mv.versi)
        pesan = str(e) if isinstance(e, DataBelumCukup) else f"Gagal: {type(e).__name__}: {e}"
        db.execute(
            update(ModelVersi)
            .where(ModelVersi.id == mv.id)
            .values(
                status=StatusPelatihan.gagal,
                aktif=False,
                selesai_latih=datetime.now().replace(microsecond=0),
                catatan=pesan[:500],
            )
        )
        db.commit()
    db.refresh(mv)
    return mv


def _latih(
    db: Session,
    mv: ModelVersi,
    sekarang: datetime,
    folder: Path,
    mulai_aplikasi: date | None,
    latih_ulang_setiap: int,
    t0: float,
) -> None:
    pengaturan = db.get(Pengaturan, 1)
    k = float(pengaturan.faktor_pengaman) if pengaturan else FAKTOR_PENGAMAN
    hari_tutup = list(pengaturan.hari_tutup or []) if pengaturan else []

    # 1. Batas data: tanggal pertama yang belum selesai.
    profil = profil_jam.hitung(db, sekarang.date())
    batas = profil_jam.batas_hari_lengkap(profil, sekarang)

    # 2. Data latih.
    conn = db.connection()
    penjualan = muat_penjualan(conn, sebelum=batas, mulai_aplikasi=mulai_aplikasi)
    info = muat_produk(conn)
    tersaring = data_latih.hitung_tersaring(db, mulai_aplikasi, sebelum=batas)
    db.commit()  # akhiri transaksi baca sebelum proses panjang
    penjualan = penjualan.loc[penjualan["produk_id"].isin(info.index[info["aktif"].astype(bool)])]
    if penjualan.empty:
        raise DataBelumCukup("Data latih belum cukup: belum ada transaksi lunas")
    y_semua = buat_deret(penjualan)
    n_buka = int(hari_buka(y_semua).sum())
    if n_buka < HARI_BUKA_MINIMAL:
        raise DataBelumCukup(
            f"Data latih belum cukup: {n_buka} hari buka, dibutuhkan minimal {HARI_BUKA_MINIMAL}"
        )

    # 3. Evaluasi.
    hasil = evaluasi(penjualan, info, k, latih_ulang_setiap=latih_ulang_setiap)
    mulai_prediksi = max(hasil.akhir_data + pd.Timedelta(days=1), pd.Timestamp(batas))

    # 4. Model final dan berkasnya.
    tabel, model = prediksi_ke_depan(
        penjualan, info, hasil.parameter, hasil.pembanding_sistem, hari_tutup, mulai=mulai_prediksi
    )
    # Kelompok evaluasi ditetapkan sebelum periode uji. Kelompok model
    # final ditetapkan ulang dari data terbaru, termasuk periode uji.
    produk_final = produk_memenuhi_syarat(hasil.y, sebelum=mulai_prediksi)
    path = path_artifact(mv.id, folder)
    simpan(
        path,
        model,
        produk_model=produk_final,
        parameter=hasil.parameter,
        pembanding=hasil.pembanding_sistem,
        data_sampai=str(hasil.akhir_data.date()),
    )

    # 5. Keputusan aktivasi (US-24 KP 3).
    ks1 = hasil.ks1
    lolos = ks1["wape_model"] <= ks1["wape_pembanding_terbaik"]
    sigma_baru = hasil.sigma()
    lama = db.query(ModelVersi).filter(ModelVersi.aktif.is_(True), ModelVersi.id != mv.id).one_or_none()
    if lolos:
        versi_prediksi, sigma_model = mv.id, sigma_baru
    else:
        tabel, versi_prediksi, sigma_model = _prediksi_tanpa_model_baru(
            penjualan, info, hasil, hari_tutup, mulai_prediksi, lama, folder
        )

    catatan = _catatan(hasil, lolos, lama, tersaring, mulai_aplikasi, mulai_prediksi)
    durasi = round(jam_dinding.monotonic() - t0, 1)
    metrik = json_aman(
        {
            **hasil.ke_json(),
            "per_produk_semua": hasil.metrik_per_produk_semua(),
            "sigma": sigma_baru,
            "pembanding_sistem": hasil.pembanding_sistem,
            "produk_dimodelkan": len(hasil.produk_model),
            "produk_model_final": len(produk_final),
            "produk_aktif": int(info["aktif"].astype(bool).sum()),
            "tersaring": {
                "nomor_uji": tersaring.nomor_uji,
                "akun_uji": tersaring.akun_uji,
                "aplikasi_sebelum_mulai": tersaring.aplikasi_sebelum_mulai,
                "data_latih_aplikasi_mulai": mulai_aplikasi.isoformat() if mulai_aplikasi else None,
            },
            "durasi_detik": durasi,
            "prediksi_mulai": str(mulai_prediksi.date()),
        }
    )
    parameter = json_aman(
        {
            **hasil.parameter,
            "fitur": FITUR,
            "produk_model": hasil.produk_model,
            "produk_model_final": produk_final,
            "kandidat": hasil.tabel_validasi.to_dict(orient="records"),
        }
    )

    # 6. Tulis semuanya dalam satu transaksi.
    selesai = datetime.now().replace(microsecond=0)
    if lolos:
        db.execute(update(ModelVersi).where(ModelVersi.id != mv.id).values(aktif=False))
    db.execute(
        update(ModelVersi)
        .where(ModelVersi.id == mv.id)
        .values(
            status=StatusPelatihan.selesai,
            aktif=lolos,
            selesai_latih=selesai,
            data_mulai=hasil.y.index.min().date(),
            data_sampai=hasil.akhir_data.date(),
            jumlah_data=int(hasil.y[hasil.produk_model].notna().sum().sum()),
            parameter=parameter,
            metrik=metrik,
            path_berkas=path.name,
            catatan=catatan[:500],
        )
    )
    _simpan_prediksi(db, tabel, mulai_prediksi.date(), sigma_model, sigma_baru, versi_prediksi, selesai, hasil.pembanding_sistem)
    db.commit()
    log.info("Pelatihan %s selesai dalam %.1f detik; aktif=%s", mv.versi, durasi, lolos)


def _prediksi_tanpa_model_baru(penjualan, info, hasil: HasilEvaluasi, hari_tutup, mulai, lama, folder: Path):
    """Model baru tidak lolos: prediksi dengan model lama (berkasnya dimuat,
    fitur dihitung dari data terbaru), atau pembanding untuk semua produk bila
    belum ada model aktif. σ model diambil dari metrik model lama."""
    if lama is not None:
        if not lama.path_berkas or not (folder / lama.path_berkas).is_file():
            raise FileNotFoundError(
                f"Model baru ditolak karena WAPE lebih buruk dari pembanding. "
                f"Berkas model aktif {lama.versi} tidak ditemukan, prediksi lama dipertahankan."
            )
        isi = muat(folder / lama.path_berkas)
        tabel, _ = prediksi_ke_depan(
            penjualan, info, {}, hasil.pembanding_sistem, hari_tutup,
            mulai=mulai, model=isi["model"], produk_model=isi.get("produk_model", []),
        )
        sigma_lama = {int(p): v for p, v in ((lama.metrik or {}).get("sigma") or {}).items()}
        return tabel, lama.id, sigma_lama
    tabel, _ = prediksi_ke_depan(
        penjualan, info, {}, hasil.pembanding_sistem, hari_tutup, mulai=mulai, produk_model=[]
    )
    return tabel, None, {}


def _simpan_prediksi(
    db: Session,
    tabel: pd.DataFrame,
    mulai: date,
    sigma_model: dict[int, dict[str, float]],
    sigma_pembanding: dict[int, dict[str, float]],
    model_versi_id: int | None,
    waktu: datetime,
    pembanding: str,
) -> None:
    """Menimpa prediksi mulai tanggal `mulai` (upsert per produk dan tanggal,
    sekaligus membuang baris produk yang tidak diprediksi lagi). Prediksi
    tanggal yang sudah lewat tetap disimpan sebagai riwayat."""
    # Pertahankan id pasangan yang masih ada. Buang hanya tanggal atau
    # produk yang keluar dari horizon (hari tutup, produk nonaktif).
    tanggal = {t.date() for t in tabel["tanggal"]}
    produk = {int(p) for p in tabel["produk_id"]}
    db.execute(delete(Prediksi).where(
        Prediksi.tanggal >= mulai,
        or_(Prediksi.tanggal.not_in(tanggal), Prediksi.produk_id.not_in(produk)),
    ))
    baris = []
    for r in tabel.itertuples(index=False):
        pid = int(r.produk_id)
        sumber = sigma_model if r.metode == "model" else sigma_pembanding
        sigma = (sumber.get(pid) or {}).get(r.metode)
        # Baru memenuhi syarat setelah periode uji: belum ada galat model
        # untuk produk ini. Gunakan galat pembanding yang benar-benar diuji.
        if sigma is None and r.metode == "model":
            sigma = sigma_pembanding.get(pid, {}).get(pembanding)
        baris.append(
            {
                "produk_id": pid,
                "tanggal": r.tanggal.date(),
                "nilai": round(float(r.nilai), 4),
                "metode": MetodePrediksi(r.metode),
                "simpangan_galat": float(sigma) if sigma is not None else 0.0,
                # Versi model aktif saat prediksi dihitung, juga untuk baris
                # pembanding (pembandingnya dipilih evaluasi versi itu).
                "model_versi_id": model_versi_id,
                "dibuat_pada": waktu,
            }
        )
    if not baris:
        return
    kolom = ("nilai", "metode", "simpangan_galat", "model_versi_id", "dibuat_pada")
    if db.get_bind().dialect.name == "mysql":
        stmt = insert_mysql(Prediksi.__table__)
        upsert = stmt.on_duplicate_key_update({k: stmt.inserted[k] for k in kolom})
    else:  # SQLite di tes
        stmt = insert_sqlite(Prediksi.__table__)
        upsert = stmt.on_conflict_do_update(
            index_elements=["produk_id", "tanggal"], set_={k: stmt.excluded[k] for k in kolom}
        )
    db.execute(upsert, baris)


def _catatan(hasil: HasilEvaluasi, lolos: bool, lama, tersaring, mulai_aplikasi, mulai_prediksi) -> str:
    ks1 = hasil.ks1
    pembanding = NAMA_METODE[ks1["pembanding_terbaik"]]
    wape_m, wape_p = _persen(ks1["wape_model"]), _persen(ks1["wape_pembanding_terbaik"])
    if lolos:
        teks = (
            f"Lolos uji dan diaktifkan: WAPE model {wape_m} vs {pembanding} {wape_p} "
            f"({_persen(ks1['perbaikan'])} lebih baik)."
        )
        if not ks1["tercapai"]:
            teks += " Target KS-1 (10%) belum tercapai."
    else:
        dipakai = f"model {lama.versi} tetap dipakai" if lama else "semua produk memakai pembanding"
        teks = (
            f"Tidak diaktifkan: WAPE model {wape_m} lebih buruk dari {pembanding} {wape_p}; "
            f"{dipakai}."
        )
    celah = (mulai_prediksi - hasil.akhir_data).days - 1
    if celah > 0:
        teks += (
            f" Data terakhir {hasil.akhir_data.date():%d-%m-%Y}; {celah} hari tanpa transaksi "
            "sebelum tanggal prediksi dianggap tutup."
        )
    return f"{teks} {tersaring.ke_teks(mulai_aplikasi)}"
