# Pengujian M2: data historis dan model prediksi

Tahap M2 mencakup impor dataset ke basis data (US-30), eksplorasi data, modul prediksi `backend/app/ml/`, dan perbandingan model untuk kriteria keberhasilan KS-1 dan KS-2. Pengujian dilakukan pada 13 Desember 2026 terhadap MySQL 8.4 di Docker Compose.

Rincian perhitungan, tabel, dan grafik ada di notebook [`backend/notebooks/m2_eksplorasi_dan_model.ipynb`](../../../backend/notebooks/m2_eksplorasi_dan_model.ipynb). Angka lengkap hasil evaluasi disimpan di [`hasil-evaluasi.json`](hasil-evaluasi.json).

**Sumber data:** Matthieu Gimbert, *French bakery daily sales*, Kaggle (<https://www.kaggle.com/datasets/matthieugimbert/french-bakery-daily-sales>). Dataset hanya dipakai untuk keperluan akademik dan tidak disimpan di repositori.

## Ringkasan hasil

| Jenis uji | Alat | Hasil |
|---|---|---|
| Unit dan integrasi API (M1 + M2) | pytest, SQLite in-memory | 63 lulus: 37 tes M1, 13 tes impor, 13 tes modul ML. Dijalankan di laptop dan di container `api` |
| Impor ke MySQL compose (UAT-09) | `python -m scripts.impor_dataset`, dua kali | Lulus. Impor kedua tidak membuat data apa pun |
| Eksplorasi data dan hari tutup | Notebook | Tidak ada hari tutup mingguan sepanjang tahun; `hari_tutup` tetap `[]` |
| **KS-1** (WAPE model ≥ 10% lebih rendah) | Rolling origin 8 minggu | **Tercapai**: WAPE 0,242 vs 0,365 (*seasonal naive*), lebih rendah **33,8%** |
| **KS-2** (sisa + kurang lebih rendah) | Simulasi produksi, k = 0,5 | **Tercapai**: 12.059 unit vs 17.946 unit (rata-rata 7 hari), lebih rendah **32,8%** |
| Waktu pelatihan (PRD 5.10, ≤ 10 menit) | Notebook | Model final 0,9 detik; evaluasi lengkap dengan 84 kali pelatihan 71 detik |

## A. Impor data historis (US-30, UAT-09)

Perintah dijalankan dari folder `project/`. Folder `data/` di-mount *read-only* ke `/data` di container `api`.

```bash
docker compose exec api python -m scripts.impor_dataset
```

Impor pertama:

```text
Ringkasan impor data historis
  Baris dibaca        :   234,005
  Baris valid         :   232,679
  Baris dibuang       :     1,326
    - harga 0           :        26
    - jumlah <= 0       :     1,295
    - nama produk kosong:         5
  Rentang tanggal     : 2025-03-15 s.d. 2026-12-11 (digeser 1533 hari = 219 minggu)
  Produk dibuat       :       147
  Transaksi dibuat    :   135,685
  Item transaksi      :   230,837
  Transaksi dilewati  :         0 (sudah ada)
  Akun sistem         : dibuat
  Kategori bawaan     : dibuat
```

Impor kedua dengan perintah yang sama: produk, transaksi, dan item yang dibuat semuanya 0, **135.685 transaksi dilewati**, dan akun sistem serta kategori bawaan "sudah ada". Pemeriksaan basis data setelah impor kedua:

| Pemeriksaan | Hasil |
|---|---|
| Jumlah transaksi / nomor unik | 135.685 / 135.685 (tidak ada data ganda) |
| Item transaksi / unit | 230.837 / 362.156 (sama dengan total unit CSV bersih) |
| Total transaksi = jumlah subtotal item | Ya, untuk semua transaksi |
| Produk / stok total / kategori | 147 / 0 / 1 ("Belum dikategorikan") |
| Pergerakan stok | 0 (impor tidak menyentuh stok, PRD 7) |
| Akun "Data Historis" | Peran `sistem`, nonaktif |
| Rentang waktu transaksi | 2025-03-15 08.38 s.d. 2026-12-11 18.56, hari dalam seminggu sama dengan data asli |

Tes otomatis (`tests/test_impor.py`) memeriksa konversi harga (kelipatan Rp500, pembulatan setengah ke atas), pergeseran tanggal kelipatan 7 hari, aturan pembuangan baris, penggabungan item dalam satu tiket, harga dari transaksi terakhir, impor ulang tanpa data ganda, impor lanjutan untuk tiket yang belum ada, dan produk yang sudah diganti namanya oleh admin tidak dibuat lagi.

## B. Eksplorasi data

| Hal | Temuan |
|---|---|
| Kolom | `date`, `time`, `ticket_number`, `article`, `Quantity`, `unit_price`, dan satu kolom indeks tanpa nama yang dibuang |
| Rentang | 2 Januari 2021 – 30 September 2022: 637 hari kalender, 600 hari berjualan, 136.451 tiket |
| Produk | 149 nama di CSV, 147 setelah pembersihan. 17 produk menyumbang 80% unit |
| Nilai aneh | 1.295 baris jumlah negatif (retur/koreksi), 32 baris harga 0, nama `.`, pasangan koreksi +200/−200 "CAFE OU EAU", pesanan besar 50–55 unit, harga produk "DIVERS"/"TRAITEUR" yang berubah-ubah |
| Musiman | Puncak pada musim panas, sekitar tiga kali penjualan musim dingin |
| Hari tutup | Rabu tutup hanya pada musim dingin (Januari–awal April 2021, pertengahan November 2021–Februari 2022); Maret/April–Oktober buka setiap Rabu. Ada 8 hari libur tidak rutin |

| | |
|---|---|
| ![Penjualan harian](grafik/01-penjualan-harian.png) | ![Rabu buka per bulan](grafik/02-rabu-buka-per-bulan.png) |
| ![Produk teratas](grafik/03-produk-teratas.png) | ![Pola jam](grafik/04-pola-jam.png) |

**Keputusan hari tutup (PRD 15 butir 2).** `pengaturan.hari_tutup` tetap `[]`, sehingga tidak perlu revisi Alembic maupun skrip. Bila diisi `[3]`, sistem berhenti memprediksi hari Rabu, padahal pada 8 minggu terakhir data toko buka setiap Rabu. Rabu tutup musiman sudah tertangani aturan PRD 5.1 (hari tanpa transaksi tidak dipakai untuk pelatihan maupun evaluasi). Admin dapat mengisi hari tutup dari halaman Pengaturan (US-25) bila jadwalnya berubah.

## C. Evaluasi model (KS-1)

Data latih dibaca dari MySQL lewat `app/ml/data.py`, sama seperti worker M5 nanti.

| Pengaturan | Nilai |
|---|---|
| Periode uji | 56 hari terakhir: 17 Oktober – 11 Desember 2026 menurut tanggal sistem, atau 6 Agustus – 30 September 2022 menurut tanggal asli |
| Periode validasi | 28 hari sebelum uji (19 September – 16 Oktober 2026) |
| Produk dimodelkan | 52 dari 147 produk (terjual pada ≥ 50% hari buka dalam 8 minggu sebelum uji), mencakup 97,3% unit di periode uji |
| Parameter terpilih | Tweedie (*variance power* 1,2), 15 daun, 1.325 pohon, *learning rate* 0,03 |
| Rolling origin | 84 asal (validasi + uji); model dilatih ulang di setiap asal dengan data sebelum asal, lalu memprediksi 1–7 hari ke depan |

Pemilihan parameter (WAPE pada periode validasi):

| Fungsi galat | Daun | Pohon (*early stopping*) | WAPE validasi |
|---|---|---|---|
| **Tweedie 1,2** | **15** | **1.325** | **0,2247** |
| Poisson | 15 | 1.922 | 0,2249 |
| Tweedie 1,2 | 31 | 640 | 0,2269 |
| Poisson | 31 | 1.063 | 0,2301 |
| Tweedie 1,5 | 15 | 977 | 0,2325 |
| Tweedie 1,5 | 31 | 1.095 | 0,2340 |

Hasil pada periode uji untuk 52 produk yang dimodelkan (18.564 pasangan asal × tanggal × produk):

| Metode | WAPE | MAE (unit) | Bias |
|---|---|---|---|
| **LightGBM** | **0,242** | **3,36** | **−0,9%** |
| *Seasonal naive* | 0,365 | 5,08 | +12,8% |
| Rata-rata 7 hari | 0,386 | 5,36 | +12,8% |

**KS-1 tercapai.** WAPE model 33,8% lebih rendah daripada pembanding terbaik (*seasonal naive*), jauh di atas target 10%. Model lebih baik daripada kedua pembanding pada 47 dari 52 produk, yang mencakup 97,9% unit. Kedua pembanding memprediksi terlalu tinggi sekitar 13% karena periode uji jatuh pada masa penjualan turun setelah puncak musim panas, sedangkan bias model hampir nol.

Untuk semua 147 produk aktif, sistem memakai model untuk produk yang memenuhi syarat dan rata-rata 7 hari (pembanding terbaik di validasi) untuk produk lain. Hasilnya WAPE 0,270, dibandingkan 0,391 bila hanya memakai *seasonal naive*.

| | |
|---|---|
| ![WAPE per horizon](grafik/05-wape-per-horizon.png) | ![WAPE per produk](grafik/06-wape-per-produk.png) |

![Contoh prediksi](grafik/07-contoh-prediksi.png)

## D. Simulasi sisa dan kekurangan (KS-2)

Untuk setiap hari di periode uji, produksi disimulasikan sama dengan rekomendasi PRD 5.7, R = max(0, ⌈ŷ + k·σ⌉ − S), dengan k = 0,5, S = 0 (umur simpan 1 hari), ŷ dari prediksi pagi hari itu, dan σ dari galat 28 hari sebelumnya. Nilai rupiah memakai harga jual.

| Metode | Produksi | Sisa | Kurang | Sisa + kurang | Rupiah sisa + kurang |
|---|---|---|---|---|---|
| **LightGBM** | 48.405 | 9.817 | 2.242 | **12.059** | **Rp402.212.000** |
| *Seasonal naive* | 56.746 | 17.769 | 1.853 | 19.622 | Rp617.785.500 |
| Rata-rata 7 hari | 53.782 | 15.449 | 2.497 | 17.946 | Rp555.771.500 |

**KS-2 tercapai.** Total sisa + kurang dengan rekomendasi model 32,8% lebih rendah daripada pembanding terbaik (rata-rata 7 hari): 5.887 unit atau Rp153,6 juta lebih sedikit dalam 8 minggu. Penghematan terbesar berasal dari sisa yang jauh lebih sedikit. Kekurangan dengan model setara dengan pembanding.

![Sisa dan kurang per k](grafik/08-ks2-faktor-pengaman.png)

| k | LightGBM | *Seasonal naive* | Rata-rata 7 hari |
|---|---|---|---|
| 0 | 9.642 | 14.337 | 13.377 |
| 0,25 | 10.504 | 16.662 | 15.267 |
| 0,5 | 12.059 | 19.622 | 17.946 |
| 1 | 16.536 | 27.298 | 24.804 |
| 2 | 28.157 | 46.305 | 41.232 |

Pada setiap nilai *k* yang dicoba, total model selalu yang terkecil. Jadi hasil KS-2 tidak bergantung pada pilihan *k* = 0,5. Pada data ini *k* = 0 memberi total terkecil, tetapi kekurangannya paling banyak (4.342 unit). Nilai bawaan *k* = 0,5 dipertahankan sebagai kompromi yang mengurangi kehabisan (PRD 5.7).

## E. Keterbatasan

1. Dataset mencatat penjualan, bukan permintaan. Pada hari produk habis, permintaan sebenarnya bisa lebih tinggi, sehingga kekurangan pada simulasi bisa lebih kecil dari kenyataan (BRD bagian 10).
2. Simulasi menganggap semua produksi tersedia sepanjang hari dan sisanya tidak dijual esok hari.
3. Nilai rupiah memakai harga jual hasil konversi tetap 1 EUR = Rp17.000, bukan harga pokok.
4. Semua produk hasil impor berada di satu kategori, jadi fitur kategori belum berguna sampai admin mengategorikan produk (M3).
5. Hanya ada satu periode uji (akhir musim panas). Hasil pada musim lain bisa berbeda.

## Penjelasan singkat

- **Dependensi ML dipisah** ke `requirements-ml.txt`. Paket ML menambah sekitar 225 MB dan LightGBM butuh `libgomp1`, padahal API tidak menjalankan model, karena prediksi dibaca dari tabel `prediksi`. Image API produksi cukup memakai `requirements.txt`; worker M5 dibangun dengan `INSTALL_ML=true`. Image pengembangan memasang semuanya supaya `pytest` di container juga menguji modul ML. Paket notebook (JupyterLab, matplotlib) ada di `requirements-notebook.txt` dan hanya dipasang di laptop.
- **Notebook di `backend/notebooks/`**, karena notebook mengimpor `app.ml` dan `scripts.impor_dataset` dari paket backend dan memakai virtualenv backend. Grafik dan hasil yang dipakai laporan disimpan ke folder ini. Folder `notebooks/` dikecualikan dari image Docker.
- **Skrip impor hanya memakai pustaka standar dan SQLAlchemy**, sehingga dapat dijalankan di image API tanpa paket ML.
- **Evaluasi tanpa kebocoran data.** Semua fitur berjarak minimal 7 hari, model dilatih ulang di setiap asal hanya dengan data sebelum asal itu, dan produk yang dimodelkan ditentukan dari data sebelum periode uji. Tes `test_rolling_origin_tanpa_kebocoran_data` memastikan prediksi tidak berubah bila data pada atau sesudah asal diubah.

## Lingkungan uji

- Laptop Fedora Linux, Python 3.12 (virtualenv `backend/.venv`), pandas 3.1, LightGBM 4.7, scikit-learn 1.10.
- Docker Compose: MySQL 8.4 (zona waktu +07:00), container `api` hasil build ulang dengan paket ML.
- Notebook dijalankan dengan `jupyter nbconvert --execute`; seluruh notebook selesai sekitar 80 detik.
