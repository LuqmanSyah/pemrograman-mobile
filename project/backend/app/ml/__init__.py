"""Modul prediksi permintaan (PRD bagian 5).

Dipakai bersama oleh notebook eksplorasi (M2) dan worker pelatihan (M5),
sehingga fitur, cara evaluasi, dan simulasi di laporan sama dengan yang
berjalan di sistem.

Alur:
    data.py        ambil penjualan harian dan info produk dari database
    deret.py       deret harian per produk, hari buka, produk memenuhi syarat
    pembanding.py  seasonal naive dan rata-rata 7 hari buka
    fitur.py       fitur LightGBM (semua lag berjarak >= 7 hari)
    model.py       pelatihan, pemilihan parameter, simpan/muat berkas model
    evaluasi.py    rolling origin, WAPE/MAE/bias, kriteria KS-1
    simulasi.py    rekomendasi produksi (PRD 5.7) dan simulasi sisa/kurang KS-2
    pipeline.py    menjalankan semuanya dalam urutan PRD 5.3

Paket ini butuh requirements-ml.txt (pandas, NumPy, scikit-learn, LightGBM,
joblib), yang tidak dipasang di image API produksi.
"""

HORIZON = 7  # hari ke depan yang diprediksi (PRD 5.1)
HARI_UJI = 56  # 8 minggu terakhir (PRD 5.3)
HARI_VALIDASI = 28  # 4 minggu terakhir periode latih (PRD 5.3)
MINGGU_SYARAT = 8  # jendela aturan produk memenuhi syarat (PRD 5.2)
AMBANG_SYARAT = 0.5  # terjual pada >= 50% hari buka
FAKTOR_PENGAMAN = 0.5  # k bawaan (PRD 5.7)
