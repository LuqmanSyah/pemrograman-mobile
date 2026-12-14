# Product Requirements Document (PRD)

## Sistem Kasir (POS) dengan Prediksi Kebutuhan Stok Berbasis Machine Learning

**Studi kasus:** Toko Roti Senja (usaha fiktif)

| Atribut | Keterangan |
| --- | --- |
| Nama sistem | POS |
| Tanggal | 13 Desember 2026 |
| Penyusun | Luqman Syahreno (20240801016) |
| Mata kuliah | Pemrograman Mobile |
| Dosen pengampu | Jefry Sunupurwa Asri, S.Kom., M.Kom. |

---

## 1. Pendahuluan

### 1.1 Tujuan Dokumen

Dokumen ini menjabarkan kebutuhan bisnis di BRD menjadi spesifikasi produk: fitur, *user story* beserta kriteria penerimaan, spesifikasi model prediksi, integrasi pembayaran, pembagian API, daftar layar, dan kebutuhan non-fungsional. Dokumen ini menjadi acuan untuk desain teknis, implementasi, dan pengujian.

### 1.2 Rujukan

- BRD Sistem POS dengan Prediksi Kebutuhan Stok (`docs/BRD.md`). Kode kebutuhan bisnis (BR-xx), tujuan (BO-x), dan kriteria keberhasilan (KS-x) di dokumen ini merujuk ke BRD.
- Modul Praktikum Flutter Lanjutan pertemuan 8–14 (`docs/materi/`), sebagai standar teknis mata kuliah.

### 1.3 Ringkasan Produk

Sistem POS terdiri atas empat komponen:

1. **Aplikasi Android** (Flutter, arsitektur MVVM) untuk kasir dan pemilik.
2. **Panel admin web** (Laravel Filament) untuk mengelola data master, stok, pengguna, laporan, dan model prediksi.
3. **Backend** (FastAPI) yang menyediakan REST API dan GraphQL API, serta memproses pembayaran Midtrans.
4. **Modul prediksi** (Python) yang dijalankan terjadwal untuk melatih model dan menghasilkan prediksi permintaan.

Semua komponen memakai satu database MySQL dan dijalankan dengan Docker Compose.

### 1.4 Di Luar Lingkup

Selain yang tercantum di BRD bagian 4.2, hal berikut juga tidak dikerjakan:

- Diskon, promo, dan voucer.
- Pajak penjualan dan biaya layanan.
- Satu produk dengan beberapa satuan jual (misalnya per potong dan per loyang).
- Pengembalian dana (*refund*) untuk pembayaran Midtrans yang sudah lunas.
- Pemilihan jumlah produksi per batch atau per jam; rekomendasi diberikan per hari.

## 2. Pengguna

| Peran | Tempat bekerja | Kebutuhan utama | Keterangan |
| --- | --- | --- | --- |
| **Kasir** | Aplikasi Android | Mencatat transaksi dengan cepat dan tanpa salah | Biasanya memegang satu perangkat di meja kasir |
| **Pemilik** | Aplikasi Android | Memantau penjualan, stok, dan rekomendasi produksi dari mana saja | Dapat juga melayani transaksi seperti kasir |
| **Admin** | Panel web | Mengelola data master, stok, pengguna, dan model | Dalam studi kasus ini dijalankan oleh pemilik dengan akun panel tersendiri |

Akun aplikasi (kasir dan pemilik) disimpan di tabel `users` dan dikelola FastAPI. Akun panel disimpan di tabel `admins` yang terpisah, mengikuti pola modul pertemuan 12.

## 3. Gambaran Sistem

### 3.1 Komponen dan Alur Data

```text
 Aplikasi Android (Flutter MVVM)                     Browser admin
   | REST: login, katalog, transaksi                   |
   | GraphQL: dashboard, laporan, prediksi             |
   v                                                   v
 +----------------------------+  Latih dan baca +-------------------------+
 | FastAPI                    |<----------------| Laravel + Filament      |
 |  - REST API                |  API internal   |  - data master, stok    |
 |  - GraphQL API (/graphql)  |                 |  - laporan, model       |
 |  - notifikasi Midtrans     |                 +------------+------------+
 +--------+---------+---------+                              |
          |         |  antrekan pelatihan                    |
          |         v                                        |
          |  +----------------------------+                  |
          |  | Worker prediksi (terjadwal)|                  |
          |  | latih model, simpan        |                  |
          |  | prediksi                   |                  |
          |  +-------------+--------------+                  |
          v                v                                 v
 +-----------------------------------------------------------------------+
 | MySQL (tabel domain: Alembic, tabel internal panel: Laravel)          |
 +-----------------------------------------------------------------------+

 FastAPI ---- membuat transaksi Snap, cek status ----> Midtrans (sandbox)
 FastAPI <--------- notifikasi status pembayaran ----- Midtrans (sandbox)
```

### 3.2 Prinsip Pembagian REST dan GraphQL

| API | Dipakai untuk | Alasan |
| --- | --- | --- |
| **REST** | Autentikasi, katalog kasir, membuat transaksi, pembayaran, webhook Midtrans | Operasinya sederhana dan sering dipanggil; mudah diuji, di-*cache*, dan diberi *rate limit* per endpoint |
| **GraphQL** | Dashboard, laporan, prediksi, rekomendasi, kartu stok | Datanya bertingkat dan kebutuhannya berbeda per layar; aplikasi cukup meminta field yang dibutuhkan dalam satu request |

Rincian endpoint dan operasi ada di bagian 8.

## 4. Kebutuhan Fungsional

Setiap *user story* (US) memiliki kriteria penerimaan (KP) yang menjadi dasar pengujian. Prioritas mengikuti MoSCoW di BRD.

### 4.1 Autentikasi dan Pengguna (BR-05)

**US-01: Masuk ke aplikasi** (M)
Sebagai kasir atau pemilik, saya ingin masuk dengan email dan password agar hanya orang yang berwenang yang dapat memakai aplikasi.

1. Login berhasil mengarahkan pengguna ke layar awal sesuai peran: kasir ke layar Kasir, pemilik ke Dashboard.
2. Email atau password salah menampilkan pesan yang sama: "Email atau password salah".
3. Akun nonaktif ditolak dengan pesan "Akun dinonaktifkan oleh admin".
4. Sesi tetap tersimpan setelah aplikasi ditutup. Token disimpan di penyimpanan aman perangkat. Access token yang kedaluwarsa diperbarui otomatis dengan refresh token; bila refresh token ditolak, pengguna diarahkan kembali ke layar Login.
5. Aplikasi tidak menyediakan pendaftaran akun mandiri.

**US-02: Mengelola akun aplikasi** (M)
Sebagai admin, saya ingin membuat, mengubah, dan menonaktifkan akun kasir dan pemilik agar hak akses dapat diatur dari satu tempat.

1. Admin dapat membuat akun dengan nama, email, peran (kasir atau pemilik), dan password awal.
2. Email harus unik.
3. Akun yang dinonaktifkan tidak dapat login, dan request berikutnya dengan token lama dibalas 403.
4. Akun yang sudah memiliki transaksi tidak dapat dihapus, hanya dinonaktifkan.
5. Admin dapat mengatur ulang password akun.
6. Password disimpan dalam bentuk hash Argon2id yang dapat diverifikasi oleh FastAPI.

**US-03: Masuk ke panel admin** (M)
Sebagai admin, saya ingin masuk ke panel web dengan akun panel agar data master dan laporan hanya dapat diakses oleh admin.

1. Akun panel tersimpan di tabel `admins`, terpisah dari akun aplikasi.
2. Akun admin pertama dibuat dari variabel lingkungan saat sistem pertama kali dijalankan.

### 4.2 Produk dan Kategori (BR-04)

**US-04: Mengelola kategori** (M)
Sebagai admin, saya ingin mengelola kategori produk agar katalog kasir tersusun rapi.

1. Admin dapat menambah, mengubah nama, mengatur urutan, dan menonaktifkan kategori.
2. Kategori yang masih dipakai produk tidak dapat dihapus, hanya dinonaktifkan.

**US-05: Mengelola produk** (M)
Sebagai admin, saya ingin mengelola data produk agar katalog dan harga selalu sesuai.

1. Data produk: nama (unik), kategori, harga jual (bilangan bulat rupiah, lebih dari 0), umur simpan dalam hari (bawaan 1), foto (opsional), dan status aktif.
2. Produk nonaktif tidak tampil di katalog kasir dan tidak diprediksi, tetapi tetap muncul di laporan dan riwayat.
3. Perubahan harga hanya berlaku untuk transaksi baru. Setiap baris transaksi menyimpan harga saat transaksi terjadi.
4. Produk yang sudah pernah terjual tidak dapat dihapus, hanya dinonaktifkan.
5. Foto diunggah dari panel dalam format JPG, PNG, atau WebP berukuran paling besar 2 MB, lalu dipotong persegi. Berkas disimpan di penyimpanan bersama panel dan backend; database hanya menyimpan path-nya, dan backend menyajikannya untuk aplikasi. Produk tanpa foto, termasuk produk hasil impor, menampilkan gambar pengganti.

**US-06: Melihat katalog di aplikasi** (M)
Sebagai kasir, saya ingin melihat produk aktif beserta harga dan stoknya agar dapat melayani pembeli dengan cepat.

1. Katalog menampilkan foto, nama, harga dalam format Rupiah, dan stok saat ini.
2. Kasir dapat mencari produk berdasarkan nama dan menyaring berdasarkan kategori.
3. Produk dengan stok 0 ditandai "Habis" dan tidak dapat dipilih.
4. Katalog dapat dimuat ulang dengan menarik layar ke bawah (*pull-to-refresh*).

### 4.3 Transaksi Kasir (BR-01, BR-02, BR-12, BR-13)

**US-07: Menyusun keranjang** (M)
Sebagai kasir, saya ingin memasukkan produk ke keranjang dan mengubah jumlahnya agar pesanan pembeli tercatat lengkap.

1. Mengetuk produk menambah jumlahnya di keranjang sebanyak 1.
2. Jumlah dapat diubah dengan tombol tambah dan kurang atau diketik langsung, dan item dapat dihapus.
3. Jumlah per produk tidak dapat melebihi stok yang tampil.
4. Total belanja diperbarui setiap kali isi keranjang berubah.
5. Mengosongkan keranjang meminta konfirmasi.
6. Isi keranjang tidak hilang saat kasir berpindah layar di dalam aplikasi.

**US-08: Menerima pembayaran tunai** (M)
Sebagai kasir, saya ingin mencatat pembayaran tunai dan melihat kembaliannya agar transaksi selesai tanpa salah hitung.

1. Kasir mengisi uang diterima, atau memakai tombol cepat: "Uang pas", Rp20.000, Rp50.000, Rp100.000.
2. Tombol **Selesaikan** hanya aktif bila uang diterima sama dengan atau lebih besar dari total.
3. Kembalian ditampilkan sebelum transaksi diselesaikan.
4. Server menyimpan transaksi dan mengurangi stok dalam satu transaksi database. Bila stok salah satu produk ternyata tidak cukup (misalnya baru saja dijual kasir lain), seluruh transaksi ditolak dan aplikasi menyebutkan produk yang stoknya kurang.
5. Tombol Selesaikan tidak dapat ditekan dua kali. Setiap transaksi membawa kunci idempoten, sehingga pengiriman ulang karena jaringan lambat tidak membuat transaksi ganda.
6. Bila request gagal karena jaringan, keranjang tetap utuh dan kasir dapat mencoba lagi.

**US-09: Melihat struk digital** (M)
Sebagai kasir, saya ingin melihat struk setelah transaksi selesai agar dapat menunjukkannya kepada pembeli.

1. Struk memuat nomor transaksi, tanggal dan jam, nama kasir, daftar item (nama, jumlah, harga, subtotal), total, metode pembayaran, uang diterima, dan kembalian (untuk tunai).
2. Tombol **Transaksi baru** mengosongkan keranjang dan kembali ke katalog.

**US-10: Melihat riwayat transaksi** (S)
Sebagai kasir, saya ingin melihat transaksi yang sudah saya buat agar dapat memeriksa ulang bila ada pertanyaan dari pembeli.

1. Kasir hanya melihat transaksinya sendiri; pemilik melihat semua transaksi dan dapat menyaring berdasarkan kasir.
2. Daftar menampilkan transaksi hari ini secara bawaan, dan tanggal lain dapat dipilih.
3. Setiap transaksi menampilkan nomor, jam, total, metode, dan status.
4. Membuka transaksi menampilkan struknya.

**US-11: Membatalkan transaksi** (C)
Sebagai admin, saya ingin membatalkan transaksi yang salah input agar laporan dan stok tetap benar.

1. Hanya transaksi tunai berstatus lunas pada hari yang sama yang dapat dibatalkan, melalui panel admin.
2. Alasan pembatalan wajib diisi.
3. Status berubah menjadi `dibatalkan` dan stok setiap item dikembalikan.
4. Transaksi yang dibatalkan tidak dihitung di laporan dan tidak dipakai sebagai data latih.

### 4.4 Pembayaran Non-Tunai melalui Midtrans (BR-14)

**US-12: Menerima pembayaran non-tunai** (S)
Sebagai kasir, saya ingin menerima pembayaran QRIS dan metode non-tunai lain agar pembeli yang tidak membawa uang tunai tetap dapat membeli.

1. Saat kasir memilih **Non-tunai**, server membuat transaksi berstatus `menunggu_pembayaran`, menahan stok semua item, lalu membuat sesi pembayaran Midtrans Snap yang berlaku 15 menit.
2. Aplikasi menampilkan halaman pembayaran Midtrans di dalam aplikasi. Pembeli memindai QRIS atau memilih metode lain yang tersedia.
3. Selama menunggu, aplikasi menanyakan status transaksi ke backend setiap 3 detik dan otomatis menampilkan struk begitu status menjadi `lunas`.
4. Status transaksi hanya ditentukan oleh backend berdasarkan notifikasi Midtrans atau API status Midtrans, bukan berdasarkan halaman yang tampil di aplikasi.

**US-13: Menangani pembayaran yang tidak berhasil** (S)
Sebagai kasir, saya ingin tahu bila pembayaran non-tunai gagal agar dapat menawarkan cara bayar lain.

1. Kasir dapat membatalkan pembayaran yang masih menunggu. Backend membatalkan transaksi di Midtrans, lalu mengubah status menjadi `gagal`.
2. Pembayaran yang kedaluwarsa, ditolak, atau dibatalkan mengubah status menjadi `gagal` dan mengembalikan stok yang ditahan.
3. Setelah pembayaran gagal, isi keranjang masih ada sehingga kasir dapat langsung beralih ke pembayaran tunai.

**US-14: Mencatat notifikasi Midtrans dengan aman** (S)
Sebagai admin, saya ingin status pembayaran tercatat akurat agar uang yang diterima sesuai dengan transaksi.

1. Backend memverifikasi tanda tangan (`signature_key`) setiap notifikasi dan mencocokkan nominalnya dengan total transaksi. Notifikasi yang tidak valid ditolak.
2. Notifikasi yang sama dapat diterima berkali-kali tanpa mengubah stok lebih dari sekali.
3. Status akhir tidak dapat berubah mundur: transaksi `lunas` tidak dapat menjadi `gagal`.
4. Proses terjadwal memeriksa transaksi yang masih `menunggu_pembayaran` lebih dari 20 menit ke API status Midtrans, untuk menangani notifikasi yang tidak sampai.
5. Panel admin menampilkan detail pembayaran: jenis pembayaran, waktu lunas, dan ID transaksi Midtrans.

### 4.5 Stok (BR-02, BR-03)

**US-15: Mencatat hasil produksi** (M)
Sebagai admin, saya ingin mencatat jumlah produksi setiap pagi agar stok di sistem sesuai dengan barang di etalase.

1. Panel menyediakan formulir banyak baris (produk dan jumlah) untuk satu tanggal produksi.
2. Tombol **Isi dari rekomendasi** mengisi jumlah setiap produk dengan rekomendasi produksi hari itu. Admin tetap dapat mengubahnya.
3. Jumlah harus lebih dari 0.
4. Setiap pencatatan masuk ke kartu stok beserta nama admin dan waktunya.

**US-16: Menyesuaikan stok** (M)
Sebagai admin, saya ingin mengoreksi stok yang tidak sesuai agar angka di sistem dapat dipercaya.

1. Jenis penyesuaian: sisa/terbuang, rusak, dan koreksi (tambah atau kurang).
2. Alasan wajib diisi.
3. Stok tidak boleh menjadi negatif.

**US-17: Mencatat sisa akhir hari** (M)
Sebagai admin, saya ingin mencatat produk yang tersisa saat toko tutup agar jumlah produk terbuang dapat dipantau.

1. Halaman **Sisa akhir hari** menampilkan produk berumur simpan 1 hari yang masih memiliki stok.
2. Jumlah sisa terisi sama dengan stok, dan admin dapat mengubahnya sebelum menyimpan.
3. Sisa dicatat sebagai penyesuaian berjenis "sisa", dan stok produk berkurang sebesar jumlah tersebut.
4. Data sisa muncul di laporan dalam unit dan nilai rupiah.

**US-18: Melihat kartu stok** (M)
Sebagai admin, saya ingin melihat riwayat pergerakan stok setiap produk agar selisih stok dapat ditelusuri.

1. Kartu stok menampilkan tanggal dan jam, jenis pergerakan (produksi, penjualan, pengembalian, penyesuaian), jumlah (+/−), saldo setelah pergerakan, dan referensinya (nomor transaksi atau nama admin).
2. Saldo terakhir di kartu stok selalu sama dengan stok produk (KS-3).

**US-19: Melihat stok di aplikasi** (M)
Sebagai kasir atau pemilik, saya ingin melihat stok semua produk agar tahu produk apa yang hampir habis.

1. Daftar stok dapat diurutkan dari stok terkecil.
2. Untuk pemilik, produk yang berisiko habis sebelum toko tutup (US-22) diberi tanda.

### 4.6 Prediksi dan Rekomendasi (BR-07, BR-08, BR-11)

**US-20: Melihat prediksi permintaan** (M)
Sebagai pemilik, saya ingin melihat perkiraan penjualan setiap produk untuk 7 hari ke depan agar dapat merencanakan produksi.

1. Prediksi ditampilkan per produk per hari di panel dan di aplikasi (peran pemilik).
2. Setiap produk memiliki grafik penjualan aktual 4 minggu terakhir yang disambung dengan prediksi 7 hari ke depan.
3. Produk yang tidak memenuhi syarat model (bagian 5.2) tetap memiliki prediksi dari metode pembanding dan diberi label "pembanding".

**US-21: Melihat rekomendasi produksi** (M)
Sebagai pemilik, saya ingin melihat berapa banyak setiap produk yang sebaiknya dibuat agar sisa dan kehabisan berkurang.

1. Rekomendasi tersedia untuk hari ini dan besok.
2. Setiap baris menampilkan prediksi, stok yang masih layak jual, faktor pengaman, dan jumlah rekomendasi (rumus di bagian 5.7).
3. Daftar diurutkan dari rekomendasi terbesar.

**US-22: Mendapat peringatan produk berisiko habis** (M)
Sebagai pemilik, saya ingin tahu produk mana yang akan habis sebelum toko tutup agar dapat menambah produksi tepat waktu.

1. Selama jam buka, sistem membandingkan stok saat ini dengan perkiraan sisa permintaan hari itu (bagian 5.9).
2. Produk dengan stok lebih kecil dari perkiraan sisa permintaan ditandai "berisiko habis", beserta selisihnya.
3. Peringatan tampil di Dashboard aplikasi dan di Dashboard panel.

**US-23: Memeriksa kualitas model** (S)
Sebagai admin, saya ingin melihat seberapa akurat model agar tahu apakah prediksinya layak dipercaya.

1. Halaman **Model** menampilkan versi model aktif, tanggal pelatihan, jumlah data, serta WAPE, MAE, dan bias model dibandingkan metode pembanding.
2. Metrik ditampilkan untuk keseluruhan dan per produk.
3. Hasil simulasi sisa dan kekurangan (KS-2) ditampilkan dalam unit dan nilai rupiah.

**US-24: Melatih ulang model** (S)
Sebagai admin, saya ingin model diperbarui dengan data terbaru agar prediksi mengikuti perubahan pola penjualan.

1. Model dilatih ulang otomatis setiap malam pada jam yang diatur (bawaan 23.00 WIB).
2. Admin dapat memulai pelatihan dari panel. Proses berjalan di latar belakang, dan panel menampilkan statusnya (antre, berjalan, selesai, gagal).
3. Model baru hanya diaktifkan bila hasil ujinya tidak lebih buruk daripada metode pembanding terbaik. Bila lebih buruk, model lama tetap dipakai dan alasannya dicatat.
4. Setelah pelatihan, prediksi 7 hari ke depan dihitung ulang dan disimpan.

**US-25: Mengatur parameter prediksi** (S)
Sebagai admin, saya ingin mengatur faktor pengaman dan jadwal pelatihan agar rekomendasi sesuai dengan kebijakan toko.

1. Pengaturan: faktor pengaman *k* (0–2, bawaan 0,5), jam pelatihan harian, dan hari tutup mingguan.
2. Perubahan faktor pengaman langsung berlaku pada rekomendasi tanpa perlu melatih ulang model.

### 4.7 Laporan dan Dashboard (BR-09, BR-10, BR-15)

**US-26: Melihat dashboard di panel** (S)
Sebagai admin, saya ingin melihat ringkasan penjualan hari ini agar kondisi toko terpantau dalam sekali lihat.

1. Kartu statistik: omzet hari ini, jumlah transaksi, dan rata-rata nilai transaksi, masing-masing dibandingkan dengan hari yang sama minggu lalu.
2. Grafik omzet 30 hari terakhir.
3. Lima produk terlaris hari ini.
4. Porsi metode pembayaran (tunai dan Midtrans).
5. Daftar produk berisiko habis (US-22).

**US-27: Melihat laporan penjualan** (S)
Sebagai admin, saya ingin melihat laporan penjualan untuk periode tertentu agar usaha dapat dievaluasi.

1. Laporan dapat disaring berdasarkan rentang tanggal dan dikelompokkan per hari, minggu, atau bulan.
2. Laporan per produk: unit terjual dan omzet.
3. Laporan per jam: rata-rata penjualan per jam untuk setiap hari dalam seminggu, ditampilkan sebagai peta warna (*heatmap*).
4. Laporan sisa: unit dan nilai rupiah produk yang tersisa per periode.
5. Hanya transaksi berstatus `lunas` yang dihitung.

**US-28: Melihat dashboard di aplikasi** (S)
Sebagai pemilik, saya ingin melihat ringkasan penjualan dan prediksi di ponsel agar tidak harus membuka panel.

1. Dashboard aplikasi menampilkan omzet dan jumlah transaksi hari ini, grafik omzet 7 hari, produk berisiko habis, dan rekomendasi produksi besok.
2. Data diambil dengan satu request GraphQL.
3. Halaman menampilkan keadaan memuat, galat dengan tombol coba lagi, dan data, serta dapat dimuat ulang dengan menarik layar.

**US-29: Mengekspor laporan** (C)
Sebagai admin, saya ingin mengekspor laporan ke CSV agar dapat diolah di aplikasi lain.

1. Tombol **Ekspor CSV** di panel mengekspor baris laporan sesuai filter yang sedang aktif.

### 4.8 Impor Data Historis (BR-06)

**US-30: Mengimpor dataset** (M)
Sebagai pengembang, saya ingin mengimpor riwayat transaksi dari dataset agar model memiliki data latih sejak sistem pertama kali dipakai.

1. Impor dijalankan dengan satu perintah di backend dan mengikuti aturan di bagian 7.
2. Impor dapat dijalankan ulang tanpa membuat data ganda.
3. Setelah selesai, perintah menampilkan ringkasan: jumlah baris dibaca, baris valid, baris dibuang beserta alasannya, produk dibuat, dan transaksi dibuat.

## 5. Spesifikasi Model Prediksi

### 5.1 Target Prediksi

Yang diprediksi adalah **jumlah unit terjual setiap produk per hari** (zona waktu WIB), dihitung dari transaksi berstatus `lunas`, termasuk transaksi hasil impor.

- Hari tanpa penjualan suatu produk diisi 0, selama produk itu aktif dan toko buka pada hari tersebut.
- Hari tanpa transaksi sama sekali dianggap toko tutup dan tidak dipakai untuk pelatihan maupun evaluasi.
- Hari tutup mingguan yang diatur di pengaturan tidak diprediksi.
- Horizon prediksi adalah 7 hari ke depan.

### 5.2 Produk yang Dimodelkan

Model utama hanya dipakai untuk produk aktif yang terjual pada sedikitnya 50% hari buka dalam 8 minggu terakhir. Produk lain memakai metode pembanding terbaik, karena data penjualannya terlalu jarang untuk dipelajari model.

### 5.3 Pembagian Data

- **Periode uji:** 8 minggu (56 hari) terakhir dari data.
- **Periode latih:** seluruh data sebelum periode uji. Bagian 4 minggu terakhir dari periode latih dipakai sebagai data validasi untuk memilih parameter model.
- Evaluasi memakai *rolling origin*: untuk setiap hari di periode uji, prediksi dibuat untuk 1–7 hari ke depan hanya dengan data sebelum hari tersebut. Semua metode dievaluasi dengan cara yang sama.
- Setelah evaluasi, model yang dipakai sehari-hari dilatih ulang dengan seluruh data.

### 5.4 Metode Pembanding

| Metode | Rumus prediksi untuk hari *t* |
| --- | --- |
| *Seasonal naive* | Penjualan pada hari yang sama satu minggu sebelumnya |
| Rata-rata bergerak 7 hari | Rata-rata penjualan 7 hari buka terakhir sebelum titik prediksi |

### 5.5 Model Utama

Model utama adalah **LightGBM** dalam bentuk satu model global untuk semua produk yang memenuhi syarat.

| Kelompok fitur | Fitur |
| --- | --- |
| Lag penjualan | Penjualan 7, 14, 21, dan 28 hari sebelumnya |
| Statistik bergerak | Rata-rata 7 dan 28 hari serta simpangan baku 28 hari, dihitung sampai 7 hari sebelum hari yang diprediksi |
| Kalender | Hari dalam seminggu, tanggal dalam bulan, bulan, minggu ke- dalam tahun |
| Produk | ID produk dan kategori (sebagai fitur kategorikal), harga jual |

Semua fitur lag berjarak minimal 7 hari. Dengan begitu, ketujuh hari ke depan dapat diprediksi sekaligus tanpa memakai hasil prediksi sebagai masukan. Fungsi galat yang dipakai (Poisson atau Tweedie, keduanya cocok untuk data hitungan dengan banyak nol) dipilih berdasarkan hasil validasi.

Bila waktu memungkinkan, *Holt-Winters* (pemulusan eksponensial dengan pola mingguan) per produk ditambahkan sebagai kandidat pembanding ketiga.

### 5.6 Metrik Evaluasi

| Metrik | Rumus | Kegunaan |
| --- | --- | --- |
| **WAPE** (utama) | Σ\|aktual − prediksi\| / Σ aktual | Galat relatif yang tetap bermakna walau banyak hari bernilai 0 |
| MAE | rata-rata \|aktual − prediksi\| | Galat dalam satuan unit |
| Bias | Σ(prediksi − aktual) / Σ aktual | Menunjukkan kecenderungan memprediksi terlalu tinggi atau terlalu rendah |

Target KS-1: WAPE model minimal 10% lebih rendah daripada WAPE metode pembanding terbaik pada periode uji.

### 5.7 Rekomendasi Produksi

Rekomendasi produksi produk *i* untuk hari *t*:

```text
R(i,t) = max(0, ceil( ŷ(i,t) + k × σ(i) ) − S(i,t))
```

| Simbol | Arti |
| --- | --- |
| ŷ(i,t) | Prediksi permintaan produk *i* pada hari *t* |
| k | Faktor pengaman dari pengaturan (bawaan 0,5) |
| σ(i) | Simpangan baku galat prediksi produk *i* pada periode uji terakhir |
| S(i,t) | Stok yang masih layak jual pada awal hari *t*: 0 untuk produk berumur simpan 1 hari, stok saat ini untuk produk lain |

Faktor pengaman menambah produksi di atas prediksi untuk mengurangi risiko kehabisan. Makin besar *k*, makin jarang produk habis tetapi makin banyak sisa.

### 5.8 Simulasi Dampak (KS-2)

Untuk setiap hari di periode uji, jumlah produksi disimulasikan sama dengan rekomendasi yang dihitung dengan data sampai hari sebelumnya. Lalu dihitung:

- **Unit sisa** = max(0, produksi − penjualan aktual)
- **Unit kurang** = max(0, penjualan aktual − produksi)

Simulasi diulang dengan prediksi dari setiap metode pembanding dan nilai *k* yang sama. Hasilnya dibandingkan dalam unit dan nilai rupiah. Karena dataset hanya mencatat penjualan, permintaan pada hari produk habis bisa lebih tinggi daripada yang tercatat (BRD bagian 10). Keterbatasan ini dicantumkan bersama hasil simulasi.

### 5.9 Perkiraan Produk Berisiko Habis

Dari data historis dihitung **profil jam**: untuk setiap hari dalam seminggu dan setiap jam, berapa proporsi penjualan harian yang biasanya terjadi setelah jam tersebut. Pada jam *j* di hari *t*:

```text
sisa_permintaan(i) = ŷ(i,t) × proporsi_setelah_jam(hari_dalam_minggu(t), j)
berisiko habis     = stok_saat_ini(i) < sisa_permintaan(i)
```

Perhitungan ini dilakukan saat dashboard diminta dan tidak memerlukan pelatihan ulang.

### 5.10 Operasional Model

- Pelatihan berjalan di proses *worker* terpisah dari proses API, sehingga API tetap responsif.
- Setiap pelatihan menyimpan berkas model dan mencatat metadata versi: tanggal, rentang data, parameter, metrik, dan status aktif.
- Prediksi 7 hari ke depan untuk semua produk aktif disimpan di tabel prediksi, sehingga dashboard tidak perlu menjalankan model saat dibuka.
- Pelatihan dengan seluruh data impor selesai dalam waktu paling lama 10 menit di laptop pengembang.
- Pustaka: pandas, NumPy, scikit-learn, LightGBM, dan joblib. Eksplorasi data dan perbandingan model didokumentasikan dalam *notebook* sebagai bahan laporan.

## 6. Spesifikasi Integrasi Midtrans

### 6.1 Alur Pembayaran

```text
Kasir (aplikasi)          FastAPI                          Midtrans (sandbox)
  | Non-tunai               |                                   |
  |------------------------>| buat transaksi (menunggu_pembayaran),
  |                         | tahan stok                        |
  |                         |---- buat transaksi Snap --------->|
  |                         |<--- token + redirect_url ---------|
  |<-- redirect_url --------|                                   |
  | buka halaman Snap (WebView); pembeli memindai QRIS -------->|
  |                         |<--- notifikasi status (webhook) --|
  |                         | verifikasi, ubah status, stok     |
  | tanya status (3 detik)  |                                   |
  |------------------------>|  (bila belum ada notifikasi:      |
  |                         |---- cek status transaksi -------->|
  |<-- lunas / gagal -------|                                   |
  | tampilkan struk         |                                   |
```

### 6.2 Ketentuan Request

- `order_id` sama dengan nomor transaksi, sehingga setiap transaksi Midtrans dapat dilacak ke transaksi POS.
- `gross_amount` sama dengan total transaksi dalam rupiah tanpa desimal, dan sama dengan jumlah `item_details`.
- Masa berlaku pembayaran 15 menit.
- *Server key* Midtrans disimpan di variabel lingkungan backend dan tidak pernah dikirim ke aplikasi atau panel.

### 6.3 Pemetaan Status

| Status Midtrans | Status transaksi POS | Efek pada stok |
| --- | --- | --- |
| `pending` | `menunggu_pembayaran` | Stok tetap ditahan |
| `settlement`, `capture` (dengan `fraud_status` `accept`) | `lunas` | Penahanan menjadi penjualan |
| `expire`, `cancel`, `deny`, `failure` | `gagal` | Stok yang ditahan dikembalikan |

### 6.4 Lingkungan Pengembangan

Notifikasi Midtrans membutuhkan alamat server yang dapat dijangkau dari internet. Selama pengembangan:

1. Backend selalu dapat menanyakan status ke API Midtrans (US-12 KP 3 dan US-14 KP 4), sehingga sistem tetap berjalan tanpa notifikasi.
2. Untuk menguji notifikasi, server lokal dibuka sementara lewat *tunnel*, lalu alamatnya didaftarkan sebagai URL notifikasi di dasbor *sandbox* Midtrans.
3. Pembayaran dalam pengujian dan demo memakai simulator pembayaran *sandbox* Midtrans.

## 7. Aturan Impor Data Historis

| Langkah | Aturan |
| --- | --- |
| Sumber | Berkas `Bakery sales.csv` dari dataset French Bakery Daily Sales. Berkas tidak disimpan di repositori (dimasukkan ke `.gitignore`) karena lisensinya |
| Kolom | `date`, `time`, `ticket_number`, `article`, `Quantity`, `unit_price`; kolom indeks tanpa nama dibuang |
| Pembersihan | `unit_price` diubah dari teks (contoh `"0,90 €"`) menjadi angka. Baris dengan jumlah ≤ 0, harga 0, atau nama produk kosong tidak diimpor dan dihitung per alasan di ringkasan |
| Harga | Euro dikonversi dengan faktor tetap 1 EUR = Rp17.000, lalu dibulatkan ke kelipatan Rp500 terdekat. Faktor ini dipilih agar harga mendekati harga roti di Indonesia, bukan kurs pasar |
| Tanggal | Semua tanggal digeser maju dengan kelipatan 7 hari sampai tanggal terakhir dataset jatuh paling dekat sebelum tanggal impor. Pergeseran kelipatan 7 hari menjaga hari dalam seminggu tetap sama |
| Produk | Setiap nama produk unik menjadi satu produk berkategori "Belum dikategorikan", berumur simpan 1 hari, dengan harga dari transaksi terakhirnya. Admin dapat mengategorikan produk setelah impor |
| Transaksi | Baris dengan `ticket_number` yang sama menjadi satu transaksi bernomor `IMP-<ticket_number>`, berstatus `lunas`, metode tunai, dengan waktu dari baris paling awal. Item produk yang sama dalam satu tiket digabung |
| Kasir | Transaksi impor dikaitkan ke akun sistem "Data Historis" yang nonaktif |
| Stok | Impor tidak membuat pergerakan stok. Stok awal semua produk adalah 0 |
| Idempoten | Transaksi dengan nomor `IMP-` yang sudah ada dilewati |

## 8. Rancangan API

### 8.1 REST API

| Metode dan path | Fungsi | Akses |
| --- | --- | --- |
| `POST /auth/login` | Login, membalas access token dan refresh token | Publik (dibatasi *rate limit*) |
| `POST /auth/refresh` | Menukar refresh token dengan pasangan token baru | Publik |
| `GET /users/me` | Profil pengguna yang login | Kasir, pemilik |
| `GET /kategori` | Kategori aktif | Kasir, pemilik |
| `GET /produk` | Katalog produk aktif beserta stok dan URL foto; mendukung `q` dan `kategori_id` | Kasir, pemilik |
| `GET /stok` | Daftar stok produk aktif beserta kategori, terurut stok terkecil (US-19) | Kasir, pemilik |
| `POST /transaksi` | Membuat transaksi tunai atau non-tunai (header `Idempotency-Key`) | Kasir, pemilik |
| `GET /transaksi` | Riwayat transaksi; kasir hanya miliknya | Kasir, pemilik |
| `GET /transaksi/{id}` | Detail transaksi (struk) | Kasir pemilik transaksi, pemilik |
| `GET /transaksi/{id}/status` | Status pembayaran; bila masih menunggu, backend memeriksa ke Midtrans | Kasir, pemilik |
| `POST /transaksi/{id}/batal-pembayaran` | Membatalkan pembayaran Midtrans yang masih menunggu | Kasir, pemilik |
| `POST /midtrans/notifikasi` | Menerima notifikasi Midtrans | Publik, diverifikasi dengan `signature_key` |
| `POST /internal/model/latih` | Memulai pelatihan model dari panel | Hanya panel (token layanan internal) |
| `GET /internal/rekomendasi` | Rekomendasi produksi untuk form Produksi di panel (US-15) | Hanya panel (token layanan internal) |
| `POST /internal/graphql` | Skema GraphQL yang sama dengan `/graphql` untuk dashboard, prediksi, dan laporan panel, sehingga angka panel dan aplikasi berasal dari *resolver* yang sama | Hanya panel (token layanan internal) |
| `GET /health` | Pemeriksaan kesehatan layanan dan database | Publik |

### 8.2 GraphQL API

Satu endpoint `POST /graphql` dengan autentikasi JWT yang sama. Seluruh operasi hanya baca.

| Query | Isi | Akses |
| --- | --- | --- |
| `dashboard(tanggal)` | Omzet, jumlah dan rata-rata transaksi, pembanding minggu lalu, tren 7 atau 30 hari, produk terlaris, metode pembayaran, risiko habis, dan rekomendasi besok | Pemilik |
| `laporanPenjualan(mulai, sampai, kelompok)` | Omzet dan unit per periode dan per produk | Pemilik |
| `penjualanPerJam(mulai, sampai)` | Rata-rata penjualan per hari dalam seminggu dan jam | Pemilik |
| `laporanSisa(mulai, sampai, kelompok)` | Unit dan nilai sisa per periode dan produk | Pemilik |
| `daftarPrediksi`, `prediksiDihitungPada` | Prediksi 7 hari seluruh produk aktif dan waktu perhitungan | Pemilik |
| `pengaturan` | Faktor pengaman, jadwal, dan hari tutup | Pemilik |
| `prediksi(produkId, hari, hariAktual)` | Prediksi per hari beserta data aktual untuk grafik | Pemilik |
| `rekomendasiProduksi(tanggal)` | Rekomendasi produksi per produk | Pemilik |
| `produkBerisikoHabis` | Produk dengan stok di bawah perkiraan sisa permintaan | Pemilik |
| `kartuStok(produkId, mulai, sampai)` | Pergerakan stok dan saldo | Pemilik |
| `modelAktif` | Versi model aktif dan metriknya | Pemilik |

Panel admin membaca dan menulis database langsung melalui model Eloquent, mengikuti pola modul pertemuan 12. Panel memakai tiga endpoint internal di bagian 8.1 untuk memulai pelatihan, mengisi form Produksi, dan membaca dashboard, prediksi serta laporan. Panel dan aplikasi memakai perhitungan yang sama di FastAPI.

## 9. Daftar Layar

### 9.1 Aplikasi Android

| Layar | Kasir | Pemilik | User story |
| --- | --- | --- | --- |
| Login | ✓ | ✓ | US-01 |
| Kasir (katalog dan keranjang) | ✓ | ✓ | US-06, US-07 |
| Pembayaran tunai | ✓ | ✓ | US-08 |
| Pembayaran non-tunai (halaman Midtrans dan status) | ✓ | ✓ | US-12, US-13 |
| Struk | ✓ | ✓ | US-09 |
| Riwayat transaksi | Milik sendiri | Semua | US-10 |
| Stok | ✓ | ✓ (dengan tanda berisiko habis) | US-19 |
| Dashboard | | ✓ | US-22, US-28 |
| Prediksi dan rekomendasi | | ✓ | US-20, US-21 |
| Profil (info akun, keluar) | ✓ | ✓ | US-01 |

Navigasi bawah menyesuaikan peran: kasir melihat Kasir, Riwayat, Stok, Profil; pemilik melihat Dashboard, Kasir, Prediksi, Stok, Profil. Pemilik membuka Riwayat transaksi dari Dashboard.

### 9.2 Panel Admin

| Halaman | User story |
| --- | --- |
| Dashboard | US-26 |
| Produk, Kategori | US-04, US-05 |
| Pengguna aplikasi | US-02 |
| Produksi (stok masuk) | US-15 |
| Penyesuaian stok, Sisa akhir hari | US-16, US-17 |
| Kartu stok | US-18 |
| Transaksi (baca, pembatalan) | US-11, US-14 |
| Laporan | US-27, US-29 |
| Prediksi dan rekomendasi | US-20, US-21 |
| Model | US-23, US-24 |
| Pengaturan | US-25 |

## 10. Kebutuhan Non-Fungsional

| ID | Kategori | Kebutuhan |
| --- | --- | --- |
| NFR-01 | Kinerja | Menyimpan transaksi tunai selesai dalam 1 detik untuk 95% request di jaringan lokal |
| NFR-02 | Kinerja | Katalog dengan sampai 300 produk dan dashboard GraphQL tampil dalam 2 detik |
| NFR-03 | Kinerja | Pelatihan model dengan seluruh data impor selesai dalam 10 menit (bagian 5.10) |
| NFR-04 | Keamanan | Password di-hash dengan Argon2id; endpoint selain yang publik di bagian 8 wajib JWT dan diperiksa perannya |
| NFR-05 | Keamanan | Rahasia (JWT, kunci Midtrans, password database) hanya di berkas `.env` yang tidak masuk repositori |
| NFR-06 | Keamanan | Login dibatasi 5 percobaan per menit per IP di Nginx; dokumentasi API dimatikan di produksi (modul pertemuan 14) |
| NFR-07 | Integritas data | Pengurangan stok dan pembuatan transaksi terjadi dalam satu transaksi database dengan penguncian baris produk, sehingga stok tidak pernah negatif walau dua kasir menjual bersamaan |
| NFR-08 | Integritas data | Nominal uang disimpan sebagai bilangan bulat rupiah, bukan bilangan pecahan |
| NFR-09 | Kegunaan | Bahasa Indonesia; format Rupiah `Rp12.500`; zona waktu WIB; target sentuh minimal 48 dp |
| NFR-10 | Kegunaan | Transaksi tunai dapat diselesaikan dalam paling banyak 3 layar: katalog, pembayaran, struk |
| NFR-11 | Kompatibilitas | Aplikasi berjalan di Android 8.0 (API 26) atau lebih baru; panel diuji di Chrome dan Firefox versi terbaru |
| NFR-12 | Arsitektur | Aplikasi memakai MVVM: *View* (widget) hanya menampilkan state dan meneruskan aksi; *ViewModel* (`ChangeNotifier`) memegang state dan logika layar; *Repository* menjadi satu-satunya pintu ke sumber data (REST dan GraphQL) |
| NFR-13 | Pemeliharaan | Perubahan skema hanya lewat revisi Alembic; Laravel tidak memiliki migrasi untuk tabel domain |
| NFR-14 | Pengujian | Pengujian otomatis minimal: logika stok dan transaksi, verifikasi notifikasi Midtrans, dan pipeline model (pytest); ViewModel dan widget utama (flutter test); halaman panel utama (feature test Filament) |
| NFR-15 | Operasional | Stack produksi berjalan dengan `docker-compose.prod.yml`; database dan berkas model dapat dicadangkan dan dipulihkan |

## 11. Data Utama

Rancangan rinci (ERD, tipe kolom, indeks) dibuat di dokumen desain teknis. Entitas utamanya:

| Entitas | Isi pokok | Pemilik skema |
| --- | --- | --- |
| `users` | Akun aplikasi: nama, email, hash password, peran, status aktif | Alembic |
| `kategori` | Nama, urutan, status aktif | Alembic |
| `produk` | Nama, kategori, harga, umur simpan, path foto, stok saat ini, status aktif | Alembic |
| `transaksi` | Nomor, kasir, waktu, total, metode, status, uang diterima, sumber (aplikasi/impor), kunci idempoten | Alembic |
| `transaksi_item` | Produk, jumlah, harga saat transaksi, subtotal | Alembic |
| `pembayaran_midtrans` | Order ID, token Snap, jenis pembayaran, status Midtrans, waktu lunas, isi notifikasi terakhir | Alembic |
| `pergerakan_stok` | Produk, jenis, jumlah (+/−), saldo setelahnya, referensi, pencatat | Alembic |
| `model_versi` | Tanggal latih, rentang data, parameter, metrik, status aktif, lokasi berkas model | Alembic |
| `prediksi` | Produk, tanggal, nilai prediksi, metode (model/pembanding), versi model | Alembic |
| `pengaturan` | Faktor pengaman, jam pelatihan, hari tutup mingguan | Alembic |
| `admins`, `sessions`, `cache`, `jobs` | Kebutuhan internal panel | Migrasi Laravel |

## 12. Skenario Uji Penerimaan

| ID | Skenario | Hasil yang diharapkan | Terkait |
| --- | --- | --- | --- |
| UAT-01 | Login dengan akun kasir, pemilik, akun nonaktif, dan password salah | Masing-masing sesuai US-01 | US-01, US-02 |
| UAT-02 | Admin mengubah harga dan menonaktifkan produk di panel, lalu kasir memuat ulang katalog | Harga baru tampil, produk nonaktif hilang | US-05, US-06, KS-4 |
| UAT-03 | Catat produksi 10 unit, jual 3 unit tunai, catat sisa 7 unit | Stok 0; kartu stok berisi tiga pergerakan dengan saldo 10, 7, 0 | US-08, US-15, US-17, US-18, KS-3 |
| UAT-04 | Dua perangkat menjual unit terakhir produk yang sama hampir bersamaan | Satu transaksi berhasil, yang lain ditolak dengan nama produk; stok tidak negatif | US-08, NFR-07 |
| UAT-05 | Tekan Selesaikan lalu putuskan jaringan sebelum balasan diterima, kemudian kirim ulang | Hanya ada satu transaksi tersimpan | US-08 |
| UAT-06 | Bayar non-tunai dan selesaikan di simulator Midtrans | Aplikasi menampilkan struk; status sama dengan dasbor Midtrans | US-12, KS-5 |
| UAT-07 | Bayar non-tunai lalu biarkan kedaluwarsa; ulangi lalu batalkan dari aplikasi | Status `gagal`, stok kembali, keranjang masih ada | US-13, KS-5 |
| UAT-08 | Kirim notifikasi Midtrans dengan tanda tangan salah, lalu kirim notifikasi valid yang sama dua kali | Notifikasi palsu ditolak; notifikasi ganda tidak mengubah stok dua kali | US-14 |
| UAT-09 | Jalankan impor dua kali | Ringkasan sesuai; tidak ada transaksi ganda | US-30 |
| UAT-10 | Jalankan pelatihan dari panel | Status berjalan lalu selesai; metrik dan prediksi 7 hari tampil | US-23, US-24 |
| UAT-11 | Bandingkan metrik model dan pembanding di halaman Model | WAPE model minimal 10% lebih rendah daripada pembanding terbaik | US-23, KS-1 |
| UAT-12 | Bandingkan hasil simulasi sisa dan kekurangan | Total unit sisa + kurang dengan model lebih rendah daripada dengan pembanding | US-23, KS-2 |
| UAT-13 | Kurangi stok sebuah produk di bawah perkiraan sisa permintaan pada siang hari | Produk tampil sebagai berisiko habis di aplikasi dan panel | US-22 |
| UAT-14 | Buka Dashboard pemilik di aplikasi dan panel | Angka di kedua tempat sama untuk tanggal yang sama | US-26, US-28 |

## 13. Rencana Pengerjaan

Urutan ini mendahulukan bagian berisiko tinggi. Eksplorasi data dan model dikerjakan di awal, karena hasilnya menentukan apakah KS-1 dan KS-2 tercapai.

| Tahap | Keluaran | User story |
| --- | --- | --- |
| M1. Fondasi | Dokumen desain teknis, Docker Compose (MySQL, FastAPI, Laravel), skema awal Alembic, autentikasi JWT, panel login | US-01, US-02, US-03 |
| M2. Data dan model | Skrip impor, *notebook* eksplorasi data, perbandingan model, hasil KS-1 dan KS-2 | US-30 |
| M3. Data master dan stok | Produk, kategori, produksi, penyesuaian, sisa akhir hari, kartu stok di panel | US-04, US-05, US-15–US-18 |
| M4. Kasir | Aplikasi Android: katalog, keranjang, pembayaran tunai, struk, riwayat, stok | US-06–US-10, US-19 |
| M5. Prediksi di sistem | Worker pelatihan, tabel prediksi, rekomendasi, peringatan, GraphQL, dashboard aplikasi dan panel | US-20–US-28 |
| M6. Midtrans | Pembayaran non-tunai, notifikasi, pengecekan terjadwal | US-12–US-14 |
| M7. Penyelesaian | Fitur C bila waktu cukup, pengujian, compose produksi, README, laporan, demo | US-11, US-29 |

Bila suatu tahap terlambat, kebutuhan berprioritas S di tahap berikutnya dikurangi lebih dulu, sehingga semua kebutuhan M tetap selesai. Pengujian di perangkat dilakukan di emulator Android dan ponsel Android milik pengembang.

## 14. Ketertelusuran Kebutuhan

| Kebutuhan bisnis | User story |
| --- | --- |
| BR-01 Transaksi kasir | US-06, US-07, US-08, US-09 |
| BR-02 Stok berkurang otomatis | US-08, US-18 |
| BR-03 Stok masuk dan penyesuaian | US-15, US-16, US-17 |
| BR-04 Data master produk | US-04, US-05 |
| BR-05 Hak akses dan akun | US-01, US-02, US-03 |
| BR-06 Impor data historis | US-30 |
| BR-07 Prediksi permintaan | US-20 |
| BR-08 Rekomendasi dan peringatan | US-21, US-22 |
| BR-09 Laporan penjualan | US-26, US-27 |
| BR-10 Ringkasan di aplikasi | US-28 |
| BR-11 Akurasi dan pelatihan ulang | US-23, US-24, US-25 |
| BR-12 Riwayat dan struk | US-09, US-10 |
| BR-13 Pembatalan transaksi | US-11 |
| BR-14 Pembayaran Midtrans | US-12, US-13, US-14 |
| BR-15 Ekspor CSV | US-29 |
| BR-16 Cetak struk | Tidak dikerjakan pada versi ini |

## 15. Pertanyaan Terbuka

1. Izin dosen untuk memakai dataset tanpa lisensi terbuka belum dikonfirmasi (risiko R5 di BRD). Sementara ini dianggap boleh untuk keperluan akademik.
2. Hari tutup mingguan toko ditetapkan dari hasil eksplorasi data di tahap M2. Hari tutup tidak diprediksi (bagian 5.1). Hasil M2: dataset tidak menunjukkan hari tutup yang berlaku sepanjang tahun (Rabu tutup hanya pada musim dingin), sehingga pengaturan bawaan tanpa hari tutup dipertahankan. Rinciannya ada di [laporan pengujian M2](pengujian/m2/README.md).
