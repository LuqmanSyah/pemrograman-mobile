# Pengujian M4: aplikasi kasir

Tahap M4 mencakup endpoint katalog, stok, dan transaksi tunai di FastAPI, serta aplikasi Android untuk katalog, keranjang, pembayaran tunai, struk, riwayat, dan stok (US-06 sampai US-10, US-19). Pengujian dilakukan pada 14 Desember 2026 terhadap stack Docker Compose (MySQL 8.4, API, panel) berisi data impor M2 dan M3, dengan aplikasi berjalan di emulator Android `Ponsel_Emulator` (1080×2400, gestur navigasi).

## Ringkasan hasil

| Jenis uji | Alat | Hasil |
|---|---|---|
| Unit dan integrasi API (M1–M4) | pytest; SQLite in-memory dan MySQL compose | 140 lulus; 74 tes baru M4, 8 di antaranya terhadap MySQL |
| Fitur panel admin (M1–M4) | PHPUnit + Livewire, MySQL compose | 90 lulus (423 asersi); 21 tes baru dari skenario stok bersama |
| Aplikasi Android | `flutter test` dengan `ServerPalsu` | 72 lulus; 36 tes baru M4 |
| Analisis statis aplikasi | `flutter analyze` | Tanpa temuan |
| Uji manual aplikasi dan panel | Emulator Android + Chrome headless (Playwright) | 21 skenario sesuai harapan |
| **UAT-02** sisi aplikasi (harga baru, produk nonaktif) | Panel + aplikasi | **Lulus** setelah tarik untuk muat ulang |
| **UAT-03** lewat aplikasi (produksi 10, jual 3, sisa 7) | Panel + aplikasi | **Lulus**: stok 0; kartu stok 10, 7, 0 |
| **UAT-04** (dua kasir, unit terakhir) | Tes MySQL + aplikasi dan API | **Lulus**: satu terjual, yang lain 409 dengan keranjang utuh |
| **UAT-05** (balasan hilang, kirim ulang) | Tes MySQL + aplikasi lewat proksi pemutus | **Lulus**: satu transaksi, satu baris kartu stok |
| NFR-10 (jual tunai paling banyak 3 layar) | Tes widget + uji manual | Katalog dan keranjang → Pembayaran → Struk |

## A. Uji otomatis

Perintah: `pytest` dari `backend/` (tes MySQL ikut berjalan bila MySQL compose terjangkau; hanya tes itu: `pytest -m mysql`), `docker compose exec -T admin php artisan test`, `flutter test` dan `flutter analyze` dari `mobile/`.

### Backend

| Berkas | Tes | Isi |
|---|---|---|
| `tests/test_katalog.py` | 8 | Kategori aktif terurut; `foto_url` mengikuti host yang dipakai klien dan `null` tanpa foto; produk nonaktif dan produk di kategori nonaktif tidak tampil; UAT-02 (harga baru dan produk nonaktif); pencarian dan filter kategori, `%` dan `_` dibaca sebagai huruf biasa; urutan `/stok`; semua endpoint menolak tanpa token |
| `tests/test_transaksi.py` | 34 | Isi struk; stok dan kartu stok berkurang dengan `transaksi_id`; harga diambil dari basis data dan tetap tercatat di item setelah harga berubah; item ganda digabung; uang pas dan uang kurang; pemilik bisa menjual; 409 menyebut semua produk yang kurang dan tidak ada yang tersimpan; produk nonaktif "tidak dijual lagi"; stok boleh tepat 0; kiriman ulang dengan kunci sama dibalas 200 dengan isi yang sama, juga setelah stok habis; kunci baru membuat transaksi baru; kunci sama dengan isi lain atau akun lain ditolak 422; kunci dari kiriman yang ditolak 409 boleh dipakai lagi; format header dan badan; riwayat kasir hanya miliknya, filter kasir untuk pemilik, tanggal lain; struk 404 |
| `tests/test_stok.py` | 24 | 21 skenario dari `admin/tests/Fixtures/skenario-stok.json` (sama dengan panel), kekurangan ganda dikumpulkan, produk tidak ada, dan penjaga bahwa berkas skenario memang terbaca |
| `tests/test_penguncian_mysql.py` | 8 | **UAT-04** unit terakhir hanya terjual sekali; 10 kasir berebut 5 unit; keranjang berurutan terbalik tidak *deadlock* (10 putaran, rantai saldo utuh); penjualan bersamaan dengan pencatatan sisa panel; `CHECK` MySQL menolak stok negatif; **UAT-05** kiriman ulang berurutan dan kiriman kembar bersamaan pada unit terakhir; nomor TRX dibuat dari id dalam transaksi yang sama |

Tes MySQL memakai basis data terpisah `pos_uji` yang dibuat ulang setiap kali dijalankan, jadi data di `pos` tidak tersentuh. Supaya penjualan benar-benar bersamaan, koneksi ketiga mengunci baris produk lebih dulu; tes menunggu sampai semua thread tercatat menunggu kunci di `performance_schema.data_lock_waits`, lalu melepas kunci. Kedelapan tes selesai dalam sekitar 5 detik dan lulus lima kali berturut-turut.

### Panel

| Berkas | Tes | Isi |
|---|---|---|
| `tests/Feature/SkenarioStokTest.php` | 21 | Skenario bersama yang sama dengan `test_stok.py`: produksi, penjualan, sisa, rusak, koreksi, stok tepat 0, stok tidak cukup (produk dan angka yang dilaporkan), aturan jenis dan tanda yang tidak valid |

### Aplikasi

| Berkas | Tes | Isi |
|---|---|---|
| `test/ui/keranjang_viewmodel_test.dart` | 6 | Tambah dan total; jumlah tidak melebihi stok; kurangi sampai 0 menghapus; jumlah bisa diketik; kunci idempoten tetap selama isi sama; sinkronisasi harga baru dan produk nonaktif (UAT-02); penandaan dari 409 tanpa mengubah jumlah |
| `test/ui/katalog_viewmodel_test.dart` | 7 | Chip hanya untuk kategori berproduk; produk berstok di atas produk habis; cari dan filter; UAT-02; filter yang hilang kembali ke Semua; muat ulang setelah transaksi; galat jaringan |
| `test/ui/pembayaran_viewmodel_test.dart` | 6 | Kembalian dan tombol Selesaikan; berhasil; tidak terkirim dua kali; 409 dengan keranjang utuh; **UAT-05** (server menyimpan lalu koneksi putus, kirim ulang, satu transaksi); galat server biasa |
| `test/ui/riwayat_stok_viewmodel_test.dart` | 3 | Riwayat kasir; riwayat pemilik dengan ringkasan dan filter kasir; urutan dan pencarian stok |
| `test/data/transaksi_repository_test.dart` | 5 | Header `Idempotency-Key`; 409 menjadi `StokKurangException`; pemberitahuan ke pendengar; parameter riwayat; 404 |
| `test/ui/kasir_widget_test.dart` | 9 | Katalog (Rupiah, stok, Habis, filter, cari); **jual tunai dalam 3 layar** (NFR-10); papan ketik pencarian tidak muncul lagi setelah transaksi; keranjang bertahan antartab; konfirmasi Kosongkan; 409 di layar; riwayat ke struk; layar Stok; pemilik membuka Riwayat dari Dashboard |

## B. Uji manual

### Akun dan alat

Atas persetujuan pengguna, uji manual memakai akun sementara: "Kasir Uji M4" dan "Kasir Uji M4 B" (kasir), "Pemilik Uji M4" (pemilik), dan akun panel "Admin Uji". Setelah pengujian ketiga akun aplikasi dinonaktifkan (tidak bisa dihapus karena dirujuk transaksi) dan Admin Uji dihapus. Akun milik pengguna tidak dipakai maupun diubah.

Aplikasi dipasang sebagai APK debug dengan `--dart-define=API_URL=http://10.0.2.2:8001`. Port 8001 adalah proksi kecil di laptop yang meneruskan semua request ke API (8000) apa adanya, kecuali bila diberi aba-aba: balasan `POST /transaksi` berikutnya dibuang dan koneksi diputus setelah server selesai menyimpan. Proksi ini hanya dipakai untuk UAT-05 dan tidak termasuk kode proyek. Tangkapan 27 diambil dari APK yang dibangun ulang tanpa proksi (port 8000) setelah perbaikan di bagian Catatan.

### Skenario

| No | Skenario | Hasil yang diharapkan | Status |
|---|---|---|---|
| 1 | Masuk sebagai Kasir Uji M4 | Tab Kasir terbuka dengan katalog, chip kategori, dan gambar pengganti untuk produk tanpa foto | Lulus |
| 2 | Panel: Produksi CROISSANT 10, PAIN AU CHOCOLAT 1, BAGUETTE 6 | "3 produk · 17 pcs masuk ke stok" | Lulus |
| 3 | Tarik untuk muat ulang, cari "crois" | CROISSANT Rp20.500 stok 10; CROISSANT AMANDES bertanda Habis dan tidak bisa dipilih | Lulus |
| 4 | Ketuk CROISSANT tiga kali, buka keranjang | Lencana 3 di kartu; bilah "3 item · Rp61.500"; lembar keranjang dengan tombol Bayar | Lulus |
| 5 | Bayar, isi Rp50.000 | "Kurang Rp11.500", Selesaikan nonaktif | Lulus |
| 6 | Pilih Rp100.000, Selesaikan | Struk `TRX-20261214-135714`, 3 × Rp20.500, kembalian Rp38.500, tombol Transaksi baru | Lulus |
| 7 | Transaksi baru | Kembali ke katalog dengan keranjang kosong; CROISSANT stok 7 | Lulus |
| 8 | Panel: Kartu stok CROISSANT | Produksi +10 saldo 10, Penjualan −3 saldo 7 dengan referensi `TRX-20261214-135714` | Lulus |
| 9 | Panel: Sisa akhir hari, CROISSANT 7 (produk lain 0) | Tersimpan; kartu stok 10 → 7 → 0, saldo akhir 0 sama dengan stok (**UAT-03**) | Lulus |
| 10 | Aplikasi: tab Riwayat | "1 transaksi · 1 lunas · Rp61.500"; ketuk baris membuka struk yang sama | Lulus |
| 11 | Aplikasi: tab Stok, urutkan Stok terbanyak | Stok terkecil dulu dengan tanda Habis; urutan bisa diganti; jam pembaruan tampil | Lulus |
| 12 | Panel: harga BAGUETTE 17.000 → 17.500, nonaktifkan BANETTE; aplikasi: tarik untuk muat ulang | BAGUETTE Rp17.500, BANETTE hilang dari katalog (**UAT-02**). Harga dan status dikembalikan setelahnya | Lulus |
| 13 | PAIN AU CHOCOLAT (stok 1) ke keranjang, Bayar, Uang pas | Tombol tambah nonaktif karena stok 1; Selesaikan aktif | Lulus |
| 14 | Kasir Uji M4 B membeli PAIN AU CHOCOLAT terakhir lewat API, lalu emulator menekan Selesaikan | B: 201 `TRX-20261214-135715`. Emulator: "Stok tidak cukup: PAIN AU CHOCOLAT (habis)", tombol Ubah keranjang (**UAT-04**) | Lulus |
| 15 | Ubah keranjang | Katalog dimuat ulang (stok 0, Habis); keranjang tetap 1 item, ditandai "Stok habis", tombol "Periksa stok keranjang" nonaktif | Lulus |
| 16 | 2 BAGUETTE, Rp50.000, proksi diberi aba-aba, Selesaikan | API menyimpan (201) tetapi balasan dibuang; aplikasi menampilkan pesan hasil tidak pasti dan tombol "Coba lagi"; keranjang tetap | Lulus |
| 17 | Coba lagi | API membalas 200 dengan struk `TRX-20261214-135716` (kembalian Rp16.000); basis data berisi satu transaksi dengan kunci itu dan satu baris kartu stok; stok BAGUETTE 6 → 4 (**UAT-05**) | Lulus |
| 18 | Keluar, masuk sebagai Pemilik Uji M4 | Navigasi bawah pemilik; tab Dashboard berisi kartu Riwayat transaksi | Lulus |
| 19 | Dashboard → Riwayat transaksi | Semua transaksi hari ini dari kedua kasir, "3 transaksi · 3 lunas · Rp117.500"; navigasi bawah tetap tampil | Lulus |
| 20 | Saring kasir → Kasir Uji M4 B | Hanya `TRX-20261214-135715` | Lulus |
| 21 | Ketik di pencarian, buka keranjang (setelah perbaikan) | Papan ketik tertutup; tombol Bayar berjarak dari bilah gestur | Lulus |

Log API selama skenario 14–17 (urutan waktu):

```text
POST /transaksi 201 Created     ← Kasir Uji M4 B membeli unit terakhir
POST /transaksi 409 Conflict    ← emulator, PAIN AU CHOCOLAT habis
POST /transaksi 201 Created     ← emulator, tersimpan tetapi balasan dibuang proksi
POST /transaksi 200 OK          ← emulator, Coba lagi dengan kunci yang sama
```

### Aplikasi

| | |
|---|---|
| ![Login](mobile/01-login.png) 1. Masuk | ![Katalog](mobile/02-katalog.png) 1. Katalog |
| ![Cari](mobile/03-cari.png) 3. Cari "crois" | ![3 di keranjang](mobile/04-croissant-3-di-keranjang.png) 4a. Tiga CROISSANT |
| ![Keranjang](mobile/05-keranjang.png) 4b. Lembar keranjang | ![Pembayaran](mobile/06-pembayaran-awal.png) 5a. Pembayaran |
| ![Uang kurang](mobile/07-pembayaran-uang-kurang.png) 5b. Uang kurang | ![Kembalian](mobile/08-pembayaran-kembalian.png) 6a. Kembalian Rp38.500 |
| ![Struk](mobile/09-struk.png) 6b. Struk | ![Stok 7](mobile/10-katalog-stok-7.png) 7. Stok 7 setelah transaksi |
| ![Riwayat kasir](mobile/11-riwayat-kasir.png) 10a. Riwayat kasir | ![Struk dari riwayat](mobile/12-struk-dari-riwayat.png) 10b. Struk dari riwayat |
| ![Stok](mobile/13-stok.png) 11a. Stok terkecil | ![Stok terbanyak](mobile/14-stok-terbanyak.png) 11b. Stok terbanyak |
| ![UAT-02 sebelum](mobile/15-uat02-sebelum.png) 12a. Sebelum perubahan | ![UAT-02 sesudah](mobile/16-uat02-sesudah.png) 12b. Harga baru, BANETTE hilang |
| ![UAT-04 keranjang](mobile/17-uat04-keranjang.png) 13. Unit terakhir di keranjang | ![UAT-04 409](mobile/18-uat04-stok-kurang.png) 14. Ditolak 409 |
| ![Katalog setelah 409](mobile/19-uat04-katalog-setelah-409.png) 15a. Katalog dimuat ulang | ![Keranjang ditandai](mobile/20-uat04-keranjang-ditandai.png) 15b. Item ditandai "Stok habis" |
| ![Hasil tidak pasti](mobile/21-uat05-hasil-tidak-pasti.png) 16. Balasan hilang | ![Struk setelah coba lagi](mobile/22-uat05-struk-setelah-coba-lagi.png) 17. Struk setelah Coba lagi |
| ![Dashboard pemilik](mobile/23-pemilik-dashboard.png) 18. Dashboard sementara | ![Riwayat pemilik](mobile/24-pemilik-riwayat.png) 19. Riwayat semua kasir |
| ![Pilih kasir](mobile/25-pemilik-pilih-kasir.png) 20a. Pilih kasir | ![Riwayat kasir B](mobile/26-pemilik-riwayat-kasir-b.png) 20b. Hanya Kasir Uji M4 B |
| ![Keranjang setelah perbaikan](mobile/27-keranjang-jarak-bawah.png) 21. Setelah perbaikan | |

### Panel

| | |
|---|---|
| ![Produksi terisi](panel/01-produksi-terisi.png) 2a. Form Produksi | ![Produksi tersimpan](panel/02-produksi-tersimpan.png) 2b. Produksi tersimpan |
| ![Kartu stok setelah jual](panel/03-kartu-stok-setelah-jual.png) 8. Kartu stok setelah penjualan dari aplikasi | ![Sisa terisi](panel/04-sisa-terisi.png) 9a. Sisa akhir hari |
| ![Sisa tersimpan](panel/05-sisa-tersimpan.png) 9b. Sisa tersimpan | ![Kartu stok akhir](panel/06-kartu-stok-akhir.png) 9c. Kartu stok 10, 7, 0 (UAT-03) |
| ![Ubah harga](panel/07-uat02-ubah-harga.png) 12a. Harga BAGUETTE 17.500 | ![Nonaktifkan](panel/08-uat02-nonaktifkan.png) 12b. BANETTE dinonaktifkan |

## C. Transaksi uji di basis data

Transaksi berikut dibuat oleh pengujian dan tetap disimpan, karena kartu stok merujuknya. Semuanya perlu dikecualikan dari data latih model di M5 (DESAIN-TEKNIS 6.4).

| Id | Nomor | Akun | Isi | Tahap |
|---:|---|---|---|---|
| 135703 | `UJI-20261213230109` | Rina Wulandari (skrip SQL M3) | 3 CROISSANT, Rp61.500 | M3 |
| 135714 | `TRX-20261214-135714` | Kasir Uji M4 | 3 CROISSANT, Rp61.500 | M4 |
| 135715 | `TRX-20261214-135715` | Kasir Uji M4 B | 1 PAIN AU CHOCOLAT, Rp22.000 | M4 |
| 135716 | `TRX-20261214-135716` | Kasir Uji M4 | 2 BAGUETTE, Rp34.000 | M4 |

Rencana saringan di M5: nomor berawalan `UJI-`; transaksi milik akun uji (`kasir-uji-*`, `pemilik-uji-*`); dan transaksi `sumber = 'aplikasi'` sebelum tanggal mulai pemakaian nyata (`DATA_LATIH_APLIKASI_MULAI`). Kode ML belum diubah di M4.

Stok setelah pengujian: CROISSANT 0, PAIN AU CHOCOLAT 0, BAGUETTE 4 (sisa produksi uji yang tidak dicatat sebagai sisa).

## Penjelasan singkat

- **Aturan stok di dua bahasa.** Penjualan ditulis FastAPI, sedangkan produksi, penyesuaian, dan sisa ditulis panel. `backend/app/layanan/stok.py` mencerminkan `LayananStok.php`: aturan jenis dan tanda yang sama, kunci baris terurut id, saldo dihitung saat baris terkunci, satu baris kartu stok per perubahan. Kesamaannya dijaga oleh satu berkas skenario JSON yang dijalankan oleh pytest dan PHPUnit, sehingga aturan yang diubah di satu sisi saja membuat tes gagal. Versi Python tidak melakukan `COMMIT` sendiri karena transaksi, item, dan stok harus tersimpan bersama.
- **Bentuk 409.** `{"detail": {"pesan": "...", "produk": [{produk_id, nama, stok, diminta}]}}` menyebut semua produk yang bermasalah sekaligus, termasuk produk yang baru dinonaktifkan ("tidak dijual lagi", stok 0). Aplikasi menampilkan `pesan`, tidak mengosongkan keranjang, dan tidak mengubah jumlah secara otomatis. Item yang tercantum ditandai dan tombol Bayar nonaktif sampai kasir memperbaikinya. Katalog dimuat ulang agar stok yang tampil terbaru.
- **Kunci idempoten per isi keranjang.** UUID v4 dibuat saat Selesaikan pertama kali ditekan dan dipakai lagi untuk setiap kiriman ulang selama isi keranjang sama. Bila koneksi putus atau waktu habis, aplikasi tidak tahu apakah transaksi sudah tersimpan, jadi keranjang dipertahankan dan tombol menjadi "Coba lagi". Server membalas transaksi yang sudah ada (200) untuk kunci yang sama, dan menolak (422) kunci sama dengan isi atau akun lain. Di server, kunci diperiksa setelah baris produk terkunci dan dengan *snapshot* baru, sehingga kiriman kembar yang bersamaan pun tidak salah dilaporkan sebagai stok habis.
- **Nomor `TRX-YYYYMMDD-<id>`.** Baris transaksi disisipkan dengan nomor sementara, lalu nomornya diisi dari id yang baru didapat sebelum `COMMIT`. Nomor pasti unik tanpa tabel penghitung. Id minimal 4 digit seperti di wireframe (`TRX-20261213-0041`); id data nyata yang besar menjadi `TRX-20261214-135714`.
- **Riwayat pemilik.** Tab Dashboard pemilik untuk sementara berisi kartu "Riwayat transaksi". Halaman Riwayat dibuka di navigator milik tab itu sehingga navigasi bawah tetap tampil (P05). Dashboard sebenarnya dibangun di M5.
- **Endpoint stok.** `GET /stok` ditambahkan untuk layar Stok (US-19), dan sudah dicatat di PRD 8.1 dan DESAIN-TEKNIS 5.2.2. Pencarian dan filter katalog dilakukan di perangkat, sehingga tidak ada request untuk setiap huruf.

## Catatan

- Dua kekurangan tampilan ditemukan saat uji manual dan sudah diperbaiki, masing-masing dengan tes widget atau tangkapan ulang:
  1. Tombol Bayar di lembar keranjang terlalu dekat dengan bilah gestur Android (tangkapan 5 dan 17). Lembar kini menambahkan jarak sebesar *safe area* bawah (tangkapan 27).
  2. Setelah struk ditutup, fokus kembali ke kolom pencarian sehingga papan ketik muncul lagi. Fokus kini dilepas saat keranjang dibuka; tes widget "papan ketik pencarian tidak muncul lagi setelah transaksi" gagal tanpa perbaikan ini.
- Dari tangkapan 2 terlihat katalog data impor didominasi produk habis (hanya 3 dari 147 produk berstok), sehingga produk yang bisa dijual tertimbun di antara kartu Habis. Setelah pengujian, katalog diubah agar produk berstok tampil lebih dulu; tangkapan di laporan ini diambil sebelum perubahan itu.
- Riwayat pemilik menampilkan nama depan kasir. Untuk akun uji yang semuanya bernama depan "Kasir" hasilnya kurang informatif, tetapi untuk nama kasir sebenarnya (Rina, dst.) sudah cukup; filter kasir memakai nama lengkap.
- Penanda "berisiko habis" di layar Stok pemilik (US-19 KP 2) membutuhkan prediksi, jadi ditunda ke M5.
- Kolom pencatat di kartu stok berisi "Admin Uji" karena produksi dan sisa dicatat dengan akun panel uji.

## Lingkungan uji

- Docker Compose: MySQL 8.4 (zona waktu +07:00) di port 3307, API FastAPI di port 8000, panel Filament 5 di port 8080.
- Data: hasil impor M2 (147 produk, 135.685 transaksi) dan kategori contoh M3.
- Emulator Android `Ponsel_Emulator` (API 36, 1080×2400, navigasi gestur) dijalankan berjendela dengan `-gpu host`; APK debug.
- Chrome headless 1440×900 lewat Playwright untuk panel.
- Laptop: Python 3.12 (`backend/.venv`), Flutter 3.47.
