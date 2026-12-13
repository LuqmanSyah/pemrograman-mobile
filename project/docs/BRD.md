# Business Requirements Document (BRD)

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

## 1. Ringkasan Eksekutif

Toko Roti Senja adalah toko roti satu cabang yang menjual roti, kue, dan minuman. Setiap pagi pemilik harus memutuskan berapa banyak tiap produk yang dibuat. Saat ini keputusan itu diambil berdasarkan perkiraan dan pengalaman. Bila perkiraannya terlalu tinggi, roti tersisa dan terbuang karena umurnya pendek. Bila terlalu rendah, produk habis sebelum toko tutup dan pembeli pulang tanpa membeli.

Dokumen ini mendefinisikan kebutuhan bisnis untuk **sistem POS**, yaitu sistem kasir yang mencatat setiap penjualan, memantau stok produk secara langsung, dan memakai riwayat penjualan untuk **memprediksi permintaan setiap produk beberapa hari ke depan**. Dari prediksi itu sistem memberikan rekomendasi jumlah produksi harian.

Sistem terdiri atas tiga bagian: aplikasi kasir untuk perangkat Android, panel admin berbasis web untuk pemilik, dan layanan backend yang menyediakan API serta model prediksi.

## 2. Latar Belakang

### 2.1 Profil Usaha (Studi Kasus)

Toko Roti Senja adalah usaha fiktif yang dibuat untuk keperluan proyek akhir. Agar analisis dan model prediksi memakai pola penjualan yang realistis, riwayat transaksinya diambil dari dataset publik **French Bakery Daily Sales** (Kaggle). Dataset ini berisi sekitar 234 ribu baris transaksi dari sebuah toko roti di Prancis selama 1 Januari 2021 sampai 30 September 2022. Setiap baris memuat tanggal, jam, nomor struk, nama produk, jumlah, dan harga satuan.

Karakteristik usaha yang diasumsikan:

- Satu toko fisik dengan satu sampai dua kasir.
- Sebagian besar produk dibuat dan dijual pada hari yang sama, sehingga sisa di akhir hari menjadi kerugian.
- Penjualan memiliki pola yang jelas menurut hari dalam seminggu dan jam dalam sehari.
- Pemilik menangani produksi, pembelian bahan, dan pembukuan sekaligus.

### 2.2 Permasalahan Bisnis

| No | Masalah | Dampak |
| --- | --- | --- |
| P1 | Jumlah produksi harian ditentukan dengan perkiraan, bukan data | Produk tersisa dan terbuang, atau habis lebih awal sehingga penjualan hilang |
| P2 | Stok produk tidak terpantau selama jam buka | Pemilik baru tahu produk habis setelah ada pembeli yang menanyakan |
| P3 | Pencatatan penjualan belum terpusat dan sulit direkap | Laporan harian dan bulanan memakan waktu dan rawan salah hitung |
| P4 | Riwayat penjualan tidak dimanfaatkan | Pola musiman, hari ramai, dan produk terlaris tidak dipakai untuk perencanaan |

## 3. Tujuan Bisnis

| ID | Tujuan | Menjawab masalah |
| --- | --- | --- |
| BO-1 | Menyediakan pencatatan transaksi kasir yang cepat, akurat, dan terpusat | P3 |
| BO-2 | Memantau stok setiap produk secara langsung selama jam buka | P2 |
| BO-3 | Mengurangi produk tersisa dan produk habis dengan rekomendasi produksi berbasis prediksi permintaan | P1, P4 |
| BO-4 | Menyajikan laporan penjualan yang siap pakai bagi pemilik | P3, P4 |

## 4. Ruang Lingkup

### 4.1 Termasuk dalam Lingkup

1. **Aplikasi kasir Android** untuk mencatat transaksi penjualan dan melihat stok.
2. **Ringkasan untuk pemilik di aplikasi mobile**: penjualan hari ini, produk terlaris, produk yang diprediksi akan habis, dan rekomendasi produksi.
3. **Panel admin web** untuk mengelola produk, kategori, harga, pengguna, stok masuk (produksi), penyesuaian stok, dan laporan.
4. **Layanan backend** yang menyediakan API bagi aplikasi mobile.
5. **Modul prediksi** yang memperkirakan permintaan harian setiap produk untuk beberapa hari ke depan, beserta rekomendasi jumlah produksi.
6. **Impor data historis** dari dataset ke dalam sistem sebagai riwayat transaksi toko.
7. **Autentikasi dan hak akses** berdasarkan peran pengguna.
8. **Pembayaran non-tunai melalui Midtrans** (QRIS dan metode lain yang disediakan Midtrans) dengan status pembayaran yang terkonfirmasi otomatis. Integrasi memakai mode *sandbox* Midtrans, sehingga tidak ada uang sungguhan yang berpindah.

### 4.2 Di Luar Lingkup

| Hal | Alasan |
| --- | --- |
| Pembayaran Midtrans mode produksi (uang sungguhan) | Membutuhkan verifikasi badan usaha oleh Midtrans, sedangkan usaha dalam studi kasus ini fiktif |
| Lebih dari satu cabang | Studi kasus hanya satu toko |
| Manajemen bahan baku dan resep | Prediksi dibatasi pada produk jadi |
| Akuntansi, pajak, dan penggajian | Bukan fokus proyek |
| Aplikasi untuk iOS | Tidak tersedia perangkat iOS untuk pengembangan dan pengujian. Kode Flutter tetap dapat dikembangkan ke iOS di kemudian hari |
| Mode offline penuh pada aplikasi kasir | Kompleksitas sinkronisasi terlalu tinggi untuk waktu yang tersedia |
| Aplikasi untuk pelanggan dan program loyalitas | Bukan kebutuhan inti |
| Pencetakan struk ke printer fisik | Struk ditampilkan secara digital |
| Pemindaian barcode produk | Produk roti dijual tanpa kemasan berlabel dan data penjualan tidak memuat kode barcode. Kasir memilih produk dari katalog dengan pencarian dan filter kategori |

## 5. Pemangku Kepentingan dan Pengguna

### 5.1 Pemangku Kepentingan

| Pemangku kepentingan | Peran | Kepentingan |
| --- | --- | --- |
| Pemilik toko | Pengambil keputusan, pengguna utama laporan dan prediksi | Biaya terbuang berkurang, penjualan naik, laporan mudah didapat |
| Kasir | Pengguna aplikasi kasir | Transaksi cepat dan tidak membingungkan |
| Midtrans | Penyedia payment gateway (pihak eksternal) | Permintaan pembayaran dikirim sesuai ketentuan API Midtrans |
| Dosen pengampu | Penilai proyek | Kesesuaian dengan stack dan standar mata kuliah |
| Pengembang (mahasiswa) | Perancang dan pembuat sistem | Sistem selesai tepat waktu dan dapat didemonstrasikan |

### 5.2 Peran Pengguna Sistem

| Peran | Akses | Kegiatan utama |
| --- | --- | --- |
| **Admin/Pemilik** | Panel web dan aplikasi mobile | Mengelola produk dan pengguna, mencatat produksi, melihat laporan dan prediksi, menonaktifkan akun |
| **Kasir** | Aplikasi mobile | Mencatat transaksi, melihat stok, melihat riwayat transaksi miliknya |

## 6. Proses Bisnis

### 6.1 Proses Saat Ini

```text
Pagi        Pemilik memperkirakan jumlah produksi dari pengalaman
Jam buka    Kasir mencatat penjualan (kasir sederhana / buku)
            Stok tidak terpantau; produk habis diketahui saat pembeli bertanya
Tutup       Sisa produk dihitung manual, sebagian dibuang
Akhir bulan Penjualan direkap manual untuk laporan
```

### 6.2 Proses yang Diusulkan

```text
Pagi        Pemilik membuka rekomendasi produksi hari ini (hasil prediksi)
            Admin mencatat jumlah produksi sebagai stok masuk
Jam buka    Kasir mencatat transaksi di aplikasi
            Pembeli membayar tunai, atau non-tunai lewat Midtrans (mis. memindai QRIS)
            Setelah pembayaran terkonfirmasi -> transaksi selesai, stok berkurang otomatis
            Pemilik memantau stok dan penjualan secara langsung
            Produk yang menipis ditandai di aplikasi dan panel
Tutup       Admin mencatat sisa produk sebagai penyesuaian stok
Malam       Sistem memperbarui prediksi permintaan untuk hari-hari berikutnya
Kapan saja  Laporan harian, mingguan, dan bulanan tersedia di panel dan aplikasi
```

## 7. Kebutuhan Bisnis

Prioritas memakai metode MoSCoW: **M** = *Must have* (wajib), **S** = *Should have* (sangat diharapkan), **C** = *Could have* (bila waktu cukup), **W** = *Won't have this time* (tidak dikerjakan pada versi ini).

| ID | Kebutuhan | Prioritas | Tujuan |
| --- | --- | --- | --- |
| BR-01 | Kasir dapat mencatat transaksi penjualan: memilih produk, mengisi jumlah, melihat total, menerima pembayaran tunai, dan menghitung kembalian | M | BO-1 |
| BR-02 | Stok produk berkurang otomatis setiap kali transaksi tersimpan | M | BO-2 |
| BR-03 | Admin dapat mencatat stok masuk (hasil produksi) dan penyesuaian stok (sisa, rusak, terbuang) | M | BO-2 |
| BR-04 | Admin dapat mengelola data produk, kategori, harga, dan status aktif produk | M | BO-1 |
| BR-05 | Sistem membatasi akses sesuai peran pengguna; admin dapat menonaktifkan akun | M | BO-1 |
| BR-06 | Riwayat transaksi dari dataset dapat diimpor ke sistem sebagai data historis | M | BO-3 |
| BR-07 | Sistem memprediksi jumlah permintaan setiap produk untuk beberapa hari ke depan berdasarkan riwayat transaksi | M | BO-3 |
| BR-08 | Sistem memberikan rekomendasi jumlah produksi per produk dan menandai produk yang diperkirakan akan habis | M | BO-2, BO-3 |
| BR-09 | Pemilik dapat melihat laporan penjualan per periode, per produk, dan per jam | S | BO-4 |
| BR-10 | Pemilik dapat melihat ringkasan penjualan dan prediksi melalui aplikasi mobile | S | BO-3, BO-4 |
| BR-11 | Sistem menampilkan akurasi model dibandingkan metode pembanding sederhana, dan model dapat dilatih ulang | S | BO-3 |
| BR-12 | Kasir dapat melihat riwayat transaksi dan struk digital | S | BO-1 |
| BR-13 | Transaksi dapat dibatalkan (*void*) oleh admin dengan alasan tercatat, dan stok dikembalikan | C | BO-1 |
| BR-14 | Pembeli dapat membayar non-tunai melalui Midtrans; transaksi baru dianggap lunas setelah Midtrans mengonfirmasi pembayaran, dan pembayaran yang kedaluwarsa atau gagal tidak mengurangi stok | S | BO-1 |
| BR-15 | Laporan dapat diekspor ke CSV | C | BO-4 |
| BR-16 | Struk dicetak ke printer fisik | W | BO-1 |

## 8. Kriteria Keberhasilan

| ID | Kriteria | Cara mengukur | Target |
| --- | --- | --- | --- |
| KS-1 | Akurasi prediksi lebih baik daripada metode pembanding sederhana | Bandingkan galat model dengan *seasonal naive* (penjualan hari yang sama minggu lalu) dan rata-rata bergerak 7 hari pada periode uji (data beberapa bulan terakhir yang tidak dipakai untuk melatih model) | Galat model (WAPE) minimal 10% lebih rendah daripada pembanding terbaik |
| KS-2 | Rekomendasi produksi mengurangi sisa dan kehabisan | Simulasi pada periode uji: hitung unit tersisa dan unit kurang bila produksi mengikuti rekomendasi sistem, lalu bandingkan dengan produksi berdasarkan pembanding | Total unit tersisa + unit kurang lebih rendah daripada pembanding |
| KS-3 | Stok selalu sesuai dengan transaksi | Bandingkan stok di sistem dengan stok awal + stok masuk − terjual ± penyesuaian | Tidak ada selisih pada skenario uji |
| KS-4 | Perubahan oleh admin terlihat di aplikasi | Ubah harga atau status produk di panel, lalu muat ulang aplikasi | Perubahan tampil tanpa memasang ulang aplikasi |
| KS-5 | Pembayaran non-tunai tercatat sesuai status Midtrans | Lakukan pembayaran berhasil, kedaluwarsa, dan dibatalkan di simulator *sandbox* Midtrans | Status transaksi di sistem sama dengan status di dasbor Midtrans pada ketiga skenario |
| KS-6 | Seluruh kebutuhan berprioritas M selesai | Uji penerimaan (UAT) berdasarkan skenario di PRD | 100% kebutuhan M lulus |
| KS-7 | Memenuhi standar teknis mata kuliah | Daftar periksa pertemuan 14 (pengujian otomatis, compose produksi, keamanan, README, demo) | Seluruh butir terpenuhi |

## 9. Asumsi

1. Data penjualan dari dataset diperlakukan sebagai riwayat transaksi Toko Roti Senja.
2. Harga dalam euro dikonversi ke rupiah dengan kurs tetap yang ditetapkan di PRD.
3. Tanggal transaksi historis boleh digeser maju agar riwayatnya bersambung dengan tanggal demo, tanpa mengubah urutan hari dan pola mingguannya.
4. Penjualan yang tercatat dianggap sama dengan permintaan. Asumsi ini disertai keterbatasan pada bagian 10.
5. Pemilik mencatat jumlah produksi setiap pagi dan sisa produk setiap sore.
6. Perangkat kasir dan perangkat pemilik adalah ponsel atau tablet Android yang terhubung ke jaringan selama jam buka.
7. Pengembang memiliki akun Midtrans dengan akses *sandbox*. Pembayaran dalam demo dilakukan dengan simulator pembayaran milik Midtrans.

## 10. Batasan

1. **Stack teknologi ditentukan dosen:** Laravel Filament (panel admin), FastAPI dengan REST dan GraphQL (backend), Flutter dengan arsitektur MVVM (aplikasi mobile), dan MySQL sebagai database mengikuti modul praktikum.
2. **Aplikasi mobile hanya untuk Android.** Pengembang tidak memiliki perangkat iOS, sehingga aplikasi hanya dibangun dan diuji di Android (emulator dan ponsel fisik).
3. **Dikerjakan sendiri** dalam waktu satu semester, sehingga ruang lingkup harus dijaga.
4. **Lisensi dataset** tertulis "Data files © Original Authors" dan bukan lisensi terbuka. Dataset hanya dipakai untuk keperluan akademik, sumbernya dicantumkan, dan berkas aslinya tidak disebarkan ulang (tidak disimpan di repositori publik).
5. **Dataset hanya berisi penjualan**, tanpa data produksi, stok, atau sisa. Bila suatu produk habis, penjualan yang tercatat lebih rendah daripada permintaan sebenarnya, sehingga prediksi cenderung sedikit lebih rendah daripada permintaan sebenarnya.
6. **Riwayat sekitar 21 bulan dari satu toko**, sehingga pola tahunan hanya terlihat kurang dari dua siklus.
7. **Tidak ada toko nyata** untuk menguji dampak sistem secara langsung. Dampak diukur dengan simulasi pada data historis (KS-2).
8. **Midtrans hanya dipakai dalam mode *sandbox*** dan hanya menerima nominal dalam rupiah. Kunci rahasia Midtrans (*server key*) hanya disimpan di backend, tidak pernah di aplikasi mobile.

## 11. Risiko dan Mitigasi

| ID | Risiko | Kemungkinan | Dampak | Mitigasi |
| --- | --- | --- | --- | --- |
| R1 | Prediksi tidak akurat untuk produk yang jarang terjual | Tinggi | Sedang | Model difokuskan pada produk dengan penjualan rutin; produk jarang terjual memakai metode pembanding |
| R2 | GraphQL dan MVVM belum dipelajari di kelas | Sedang | Sedang | Belajar mandiri dan membuat prototipe kecil sebelum implementasi utama |
| R3 | Ruang lingkup melebar sehingga tidak selesai tepat waktu | Sedang | Tinggi | Kerjakan kebutuhan M lebih dulu; kebutuhan S dikerjakan setelah semua M selesai, dan kebutuhan C hanya bila waktu tersisa |
| R4 | Integrasi tiga layanan (Laravel, FastAPI, Flutter) dengan satu database menimbulkan bentrok skema | Sedang | Sedang | Ikuti aturan kepemilikan skema dari modul: tabel utama dikelola Alembic, Laravel hanya tabel internalnya |
| R5 | Dosen tidak mengizinkan dataset tanpa lisensi terbuka | Rendah | Tinggi | Konfirmasi lebih awal; alternatif dataset Online Retail II (CC BY 4.0) |
| R6 | Proses pelatihan model membebani server | Rendah | Rendah | Pelatihan dijalankan terjadwal di luar jam sibuk, bukan pada setiap request |
| R7 | Notifikasi pembayaran dari Midtrans (*webhook*) tidak dapat menjangkau server pengembangan yang berjalan di laptop | Tinggi | Sedang | Backend juga dapat menanyakan status pembayaran langsung ke API Midtrans; untuk demo *webhook*, server dibuka sementara lewat *tunnel* |

## 12. Tahapan Pengerjaan

Tenggat proyek adalah 11 Januari 2027. Laporan ditulis bertahap sepanjang pengerjaan, bukan hanya di tahap terakhir. Rincian tiap tahap ada di PRD bagian 13.

| Tahap | Waktu | Keluaran |
| --- | --- | --- |
| 1. Analisis kebutuhan dan spesifikasi produk | 13 Desember 2026 | BRD (dokumen ini) dan PRD |
| 2. Desain teknis dan fondasi sistem | 14–16 Desember 2026 | Arsitektur, ERD, kontrak API, struktur MVVM; Docker Compose, skema awal, autentikasi |
| 3. Eksplorasi data dan model | 17–20 Desember 2026 | Pembersihan data, analisis pola, perbandingan model, hasil KS-1 dan KS-2 |
| 4. Data master dan stok | 21–24 Desember 2026 | Backend dan panel admin untuk produk, kategori, pengguna, dan stok |
| 5. Aplikasi kasir | 25–30 Desember 2026 | Aplikasi Android untuk transaksi tunai, struk, riwayat, dan stok |
| 6. Integrasi prediksi | 31 Desember 2026 – 4 Januari 2027 | Pelatihan terjadwal, rekomendasi, peringatan, GraphQL, dashboard |
| 7. Pembayaran Midtrans | 5–7 Januari 2027 | Pembayaran non-tunai dalam mode *sandbox* |
| 8. Pengujian, deploy, laporan, dan demo | 8–11 Januari 2027 | Pengujian otomatis, UAT, compose produksi, laporan sesuai format universitas, demo |

## 13. Sumber Data

Gimbert, M. *French bakery daily sales* [Dataset]. Kaggle. <https://www.kaggle.com/datasets/matthieugimbert/french-bakery-daily-sales>. Lisensi: Data files © Original Authors. Diakses Desember 2026.

## 14. Glosarium

| Istilah | Arti |
| --- | --- |
| POS (*Point of Sale*) | Sistem kasir untuk mencatat transaksi penjualan |
| Prediksi permintaan | Perkiraan jumlah unit suatu produk yang akan terjual pada hari tertentu |
| Rekomendasi produksi | Jumlah unit yang disarankan untuk dibuat, dihitung dari prediksi permintaan |
| Metode pembanding (*baseline*) | Cara prediksi sederhana yang menjadi tolok ukur, misalnya memakai penjualan hari yang sama minggu lalu |
| *Seasonal naive* | Metode pembanding yang memprediksi penjualan sama dengan penjualan pada hari yang sama minggu sebelumnya |
| WAPE (*Weighted Absolute Percentage Error*) | Total selisih absolut antara prediksi dan penjualan aktual dibagi total penjualan aktual; makin kecil makin baik |
| Periode uji | Bagian data terakhir yang tidak dipakai untuk melatih model, dipakai untuk mengukur akurasi |
| Stok masuk | Penambahan stok dari hasil produksi |
| Penyesuaian stok | Koreksi stok karena sisa, rusak, atau terbuang |
| MoSCoW | Metode prioritas: Must, Should, Could, Won't |
| Payment gateway | Layanan pihak ketiga yang memproses pembayaran non-tunai atas nama toko |
| Midtrans | Penyedia payment gateway di Indonesia yang dipakai dalam sistem ini |
| *Sandbox* | Lingkungan uji Midtrans; pembayaran disimulasikan tanpa uang sungguhan |
| QRIS | Standar kode QR pembayaran nasional Indonesia yang dapat dibayar dari berbagai aplikasi bank dan dompet digital |
| *Webhook* | Pemberitahuan otomatis dari Midtrans ke server toko saat status pembayaran berubah |
| UAT (*User Acceptance Testing*) | Pengujian oleh pengguna untuk memastikan sistem memenuhi kebutuhan |
