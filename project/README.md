# Proyek Akhir: Sistem POS dengan Prediksi Kebutuhan Stok

Sistem kasir (POS) untuk studi kasus toko roti fiktif **Toko Roti Senja**. Sistem mencatat transaksi, memantau stok secara langsung, dan memprediksi permintaan setiap produk untuk 7 hari ke depan sebagai dasar rekomendasi produksi harian.

- **Penyusun:** Luqman Syahreno (20240801016)
- **Mata kuliah:** Pemrograman Mobile
- **Dosen pengampu:** Jefry Sunupurwa Asri, S.Kom., M.Kom.

## Dokumen

| Dokumen | Isi |
| --- | --- |
| [BRD](docs/BRD.md) | Kebutuhan bisnis, ruang lingkup, kriteria keberhasilan, risiko |
| [PRD](docs/PRD.md) | User story, spesifikasi model, integrasi Midtrans, rancangan API, rencana pengerjaan |
| [Materi](docs/materi/) | Modul praktikum dosen pertemuan 1–14 |
| [Wireframe](docs/wireframe/) | Wireframe lo-fi 17 layar Android dan 18 halaman panel admin, serta panduan gaya aplikasi Android (ekspor PNG) |
| [Desain di Penpot](https://design.penpot.app/?screen=viewer&file-id=50300f4a-74fd-8190-8009-16f4ffb34f48&page-id=50300f4a-74fd-8190-8009-16f4ffb34f49&section=interactions&index=0&share-id=6c1be9ec-1d1d-4f1c-bcbe-d25f4c361f34) | Sumber wireframe dan panduan gaya; bisa dibuka tanpa akun |
| [Mockup](docs/mockup/) | Mockup aplikasi kasir dari UTS (arsip) |

## Arsitektur

| Komponen | Teknologi | Folder |
| --- | --- | --- |
| Aplikasi kasir dan pemilik | Flutter (Android), MVVM | [`mobile/`](mobile/) |
| API | FastAPI: REST dan GraphQL (Strawberry), SQLAlchemy, Alembic | [`backend/`](backend/) |
| Model prediksi | Python (pandas, LightGBM), dijalankan terjadwal | `backend/app/ml/` |
| Panel admin | Laravel + Filament | `admin/` |
| Database | MySQL 8.4 | layanan Docker |
| Pembayaran non-tunai | Midtrans (sandbox) | dipanggil dari backend |

Semua layanan server dijalankan dengan Docker Compose. Skema tabel domain dikelola Alembic; Laravel hanya memiliki migrasi untuk tabel internalnya (`admins`, `sessions`, `cache`, `jobs`).

## Struktur Folder

```text
project/
├── docs/       # BRD, PRD, desain teknis, materi, mockup, laporan
├── backend/    # FastAPI, Alembic, model prediksi, skrip impor, pengujian
├── admin/      # Laravel + Filament (dibuat pada tahap M1)
├── mobile/     # Flutter Android
└── data/       # dataset Kaggle (tidak di-commit)
```

## Dataset

Riwayat transaksi diambil dari dataset *French bakery daily sales* (Matthieu Gimbert, Kaggle): <https://www.kaggle.com/datasets/matthieugimbert/french-bakery-daily-sales>. Lisensinya "Data files © Original Authors", sehingga dataset hanya dipakai untuk keperluan akademik dan **tidak disimpan di repositori**. Unduh `Bakery sales.csv` dari Kaggle lalu letakkan di `data/`.

## Status

| Tahap | Waktu | Status |
| --- | --- | --- |
| BRD dan PRD | 13 Des 2026 | Selesai |
| Wireframe dan panduan gaya | 13 Des 2026 | Selesai |
| M1 Fondasi | 14–16 Des 2026 | Berjalan: kerangka backend |
| M2 Data dan model | 17–20 Des 2026 | Belum |
| M3 Data master dan stok | 21–24 Des 2026 | Belum |
| M4 Kasir | 25–30 Des 2026 | Belum |
| M5 Prediksi di sistem | 31 Des 2026 – 4 Jan 2027 | Belum |
| M6 Midtrans | 5–7 Jan 2027 | Belum |
| M7 Penyelesaian | 8–11 Jan 2027 | Belum |

Cara menjalankan, akun demo, dan daftar endpoint ditambahkan setelah tahap M1 selesai.
