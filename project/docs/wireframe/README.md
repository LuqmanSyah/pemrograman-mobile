# Wireframe

Wireframe *low-fidelity* untuk aplikasi Android dan panel admin, disusun dari daftar layar di [PRD bagian 9](../PRD.md#9-daftar-layar). Sumbernya ada di Penpot, file **Wireframe POS Toko Roti Senja** ([buka di Penpot](https://design.penpot.app/?screen=viewer&file-id=50300f4a-74fd-8190-8009-16f4ffb34f48&page-id=50300f4a-74fd-8190-8009-16f4ffb34f49&section=interactions&index=0&share-id=6c1be9ec-1d1d-4f1c-bcbe-d25f4c361f34)), yang terdiri atas halaman *Mobile (Android)*, *Panel Admin (Web)*, *Komponen*, dan *Panduan Gaya Mobile*. Catatan perilaku setiap layar ditulis di bawah papan masing-masing di Penpot.

Ketentuan:

- Hanya warna abu-abu; kotak abu-abu menandai foto atau gambar.
- Data contoh (produk, harga, transaksi, metrik model) fiktif, tetapi dibuat saling konsisten antarlayar.
- Hari Rabu sebagai hari tutup hanya contoh. Hari tutup sebenarnya ditentukan saat eksplorasi data (M2).

## Aplikasi Android (360 × 800)

Kode M dipakai oleh kasir dan pemilik; kode P khusus pemilik.

| Kode | Layar | User story |
| --- | --- | --- |
| [M01](mobile/M01-login.png) | Login | US-01 |
| [M02](mobile/M02-kasir-katalog.png) | Kasir: katalog | US-06, US-07 |
| [M03](mobile/M03-kasir-keranjang.png) | Kasir: keranjang (lembar bawah) | US-07 |
| [M04](mobile/M04-pembayaran-tunai.png) | Pembayaran tunai | US-08 |
| [M05](mobile/M05-pembayaran-non-tunai.png) | Pembayaran non-tunai (Midtrans Snap di WebView) | US-12 |
| [M06](mobile/M06-pembayaran-gagal.png) | Pembayaran gagal | US-13 |
| [M07](mobile/M07-struk.png) | Struk | US-09 |
| [M08](mobile/M08-riwayat-transaksi.png) | Riwayat transaksi (milik kasir) | US-10 |
| [M09](mobile/M09-stok.png) | Stok | US-19 |
| [M10](mobile/M10-profil.png) | Profil | US-01 |
| [P01](mobile/P01-dashboard.png) | Dashboard (layar digulir, ditampilkan memanjang) | US-22, US-28 |
| [P02](mobile/P02-prediksi-rekomendasi.png) | Prediksi: rekomendasi produksi | US-20, US-21 |
| [P03](mobile/P03-prediksi-detail-produk.png) | Prediksi: detail produk | US-20 |
| [P04](mobile/P04-stok-pemilik.png) | Stok dengan tanda berisiko habis | US-19, US-22 |
| [P05](mobile/P05-riwayat-pemilik.png) | Riwayat transaksi semua kasir (dibuka dari Dashboard) | US-10 |
| [P06](mobile/P06-dashboard-memuat.png) | Dashboard: memuat | US-28 |
| [P07](mobile/P07-dashboard-galat.png) | Dashboard: galat | US-28 |

Transaksi tunai selesai dalam tiga layar (M02/M03, M04, M07) sesuai NFR-10, karena keranjang berupa lembar bawah di atas katalog.

## Panel Admin (1440 × 900)

| Kode | Halaman | User story |
| --- | --- | --- |
| [W01](web/W01-login-panel.png) | Login panel | US-03 |
| [W02](web/W02-dashboard.png) | Dashboard | US-26, US-22 |
| [W03](web/W03-produk-daftar.png) | Produk: daftar | US-05 |
| [W04](web/W04-produk-ubah.png) | Produk: ubah (termasuk foto) | US-05 |
| [W05](web/W05-kategori.png) | Kategori | US-04 |
| [W06](web/W06-pengguna-aplikasi.png) | Pengguna aplikasi | US-02 |
| [W07](web/W07-produksi.png) | Produksi | US-15 |
| [W08](web/W08-penyesuaian-stok.png) | Penyesuaian stok (daftar dan modal) | US-16 |
| [W09](web/W09-sisa-akhir-hari.png) | Sisa akhir hari | US-17 |
| [W10](web/W10-kartu-stok.png) | Kartu stok | US-18 |
| [W11](web/W11-transaksi-daftar.png) | Transaksi: daftar | US-10, US-11, US-14 |
| [W12](web/W12-transaksi-detail.png) | Transaksi: detail pembayaran Midtrans | US-14 |
| [W13](web/W13-transaksi-batalkan.png) | Transaksi: pembatalan | US-11 |
| [W14](web/W14-laporan-per-produk.png) | Laporan per produk dan ekspor CSV | US-27, US-29 |
| [W15](web/W15-laporan-per-jam.png) | Laporan per jam (peta warna) | US-27 |
| [W16](web/W16-prediksi-rekomendasi.png) | Prediksi dan rekomendasi | US-20, US-21 |
| [W17](web/W17-model.png) | Model | US-23, US-24 |
| [W18](web/W18-pengaturan.png) | Pengaturan | US-25 |

Tab laporan *Penjualan* dan *Sisa*, tab *Prediksi 7 hari*, serta tabel metrik per produk tidak digambar terpisah karena polanya sama dengan halaman di atas.

## Panduan gaya aplikasi Android

[Panduan gaya](mobile/panduan-gaya.png) menetapkan tampilan akhir aplikasi Android: warna (dengan kontras WCAG AA), tipografi Roboto per peran TextTheme Material 3, spasi, sudut, ukuran sentuh, dan komponen dasar (tombol, isian, chip, kartu produk, stepper, bilah keranjang, navigasi bawah, app bar, snackbar). Dasarnya tema Kasirku dari UTS dengan warna utama diganti oranye (#C2410C). Wireframe di atas tetap abu-abu; saat implementasi, setiap layar memakai nilai dari panduan ini melalui `ThemeData` di `lib/core/theme/`. Panel admin mengikuti tampilan bawaan Filament sehingga tidak punya panduan gaya sendiri.
