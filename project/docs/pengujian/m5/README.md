# Pengujian M5: prediksi di sistem

Tahap M5 mencakup pelatihan model oleh worker, prediksi tujuh hari, rekomendasi produksi, risiko kehabisan stok, dasbor dan laporan (US-20 sampai US-28), pengisian form Produksi (US-15 KP 2), serta tanda risiko di layar Stok pemilik (US-19 KP 2). Pengujian dilakukan pada 14 Desember 2026 dengan data impor M2, panel Filament dan aplikasi Android di emulator `Ponsel_Emulator`.

## Ringkasan hasil

| Jenis uji | Alat | Hasil |
|---|---|---|
| Unit dan integrasi API serta worker (M1–M5) | pytest, SQLite in-memory dan MySQL | 198 lulus tanpa tes dilewati, termasuk 12 tes MySQL. Ada 58 tes baru di M5. |
| Migrasi basis data | Alembic, MySQL 8.4 sementara | Revisi 0005 dan 0006 berhasil diterapkan, dibatalkan, lalu diterapkan kembali. Skema sesuai model. |
| Fitur panel admin (M1–M5) | PHPUnit dan Livewire, MySQL | 106 lulus (530 asersi), termasuk 16 tes baru M5 |
| Aplikasi Android | `flutter test` | 88 lulus, termasuk 16 tes baru M5 |
| Analisis statis aplikasi | `flutter analyze` | Tanpa temuan |
| Uji manual aplikasi dan panel | Emulator Android dan Chrome lewat Playwright | 12 skenario sesuai harapan |
| **UAT-10** (pelatihan dari panel) | Panel, worker dan MySQL | **Lulus**. Model v5 aktif dalam 56 detik, 1.029 prediksi tersimpan untuk 147 produk selama 7 hari. |
| **UAT-11** (KS-1) | Halaman Model dan hasil worker | **Lulus**. WAPE LightGBM 24,42% dibanding 36,51% untuk *seasonal naive*, turun **33,12%** dengan target minimal 10%. |
| **UAT-12** (KS-2) | Simulasi di halaman Model | **Lulus**. Total sisa dan kekurangan turun **31,62%** dari 17.946 menjadi 12.272 unit. |
| **UAT-13** (risiko habis pada siang hari) | Aplikasi dan panel, simulasi pukul 12.00 WIB | **Lulus**. Stok CROISSANT 2 unit, perkiraan permintaan 6 unit, selisih −4. |
| **UAT-14** (kesamaan angka) | Dashboard pemilik, dasbor panel dan form Produksi | **Lulus**. Kedua dasbor mencatat 4 transaksi, omzet Rp158.500 dan 2 produk berisiko. Angka rekomendasi juga sama. |

## A. Uji otomatis

Dari `backend/`, jalankan `.venv/bin/pytest -q -ra`. Dari `project/`, jalankan `docker compose exec -T admin php artisan test`. Dari `mobile/`, jalankan `flutter test --reporter expanded` dan `flutter analyze`. Tabel di bawah menghitung tes yang ditambahkan pada M5.

### Backend

| Berkas | Tes | Isi |
|---|---|---|
| [`tests/test_pelatihan.py`](../../../backend/tests/test_pelatihan.py) | 16 | Pelatihan manual dan terjadwal, respons 202 lalu 409, pemulihan setelah terputus, tiga saringan transaksi, penolakan model yang lebih buruk, data kurang dan pembaruan prediksi tanpa mengganti id |
| [`tests/test_penguncian_mysql.py`](../../../backend/tests/test_penguncian_mysql.py) | 4 | Indeks unik untuk antrean, pemicu serentak, pergeseran data impor dan perlindungan pelatihan aktif saat worker kedua berjalan |
| [`tests/test_ml.py`](../../../backend/tests/test_ml.py) | 1 | Produk baru tanpa penjualan mendapat tujuh prediksi pembanding bernilai nol. Produk nonaktif dikecualikan. |
| [`tests/test_geser_data.py`](../../../backend/tests/test_geser_data.py) | 4 | Pergeseran tanggal impor per minggu, simulasi tanpa menyimpan perubahan dan penolakan jika rentang transaksi bertumpang tindih |
| [`tests/test_rekomendasi_risiko.py`](../../../backend/tests/test_rekomendasi_risiko.py) | 17 | Stok layak jual, faktor pengaman, konsistensi REST dan GraphQL, profil jam dan ambang risiko |
| [`tests/test_ringkasan_graphql.py`](../../../backend/tests/test_ringkasan_graphql.py) | 16 | JWT, peran, akun nonaktif, token internal, satu kueri dasbor, grafik, laporan dengan omzet besar, kartu stok dan penanganan galat |

Ke-12 tes MySQL di `pos_uji` juga lulus saat dijalankan terpisah dengan `.venv/bin/pytest -m mysql -q -ra`. Delapan tes berasal dari M4. Pytest menampilkan satu peringatan deprekasi saat FastAPI mengimpor `opentelemetry._logs`.

Pengujian migrasi memakai basis data sementara. Urutan perintahnya adalah `alembic upgrade head`, `alembic downgrade 0004`, `alembic upgrade head`, lalu `alembic check`.

### Panel

| Berkas | Tes | Isi |
|---|---|---|
| [`tests/Feature/HalamanPrediksiTest.php`](../../../admin/tests/Feature/HalamanPrediksiTest.php) | 16 | Widget dasbor, pelatihan, metrik, pengaturan, pergantian tanggal lewat tombol Filament, laporan dan form Produksi saat API tersedia maupun gagal |

Setiap tes panel berjalan di dalam transaksi basis data yang dibatalkan setelah tes selesai.

### Aplikasi

| Berkas | Tes | Isi |
|---|---|---|
| [`test/data/prediksi_repository_test.dart`](../../../mobile/test/data/prediksi_repository_test.dart) | 7 | Satu permintaan GraphQL untuk Dashboard, penolakan akses kasir, pembaruan token, produk tidak ditemukan, tanggal rekomendasi, risiko per produk dan galat jaringan |
| [`test/ui/prediksi_test.dart`](../../../mobile/test/ui/prediksi_test.dart) | 9 | Pemuatan ulang setelah transaksi, galat dan Coba lagi, akses risiko di Stok sesuai peran, Dashboard P01 dan navigasi dari daftar P02 ke grafik P03 |

## B. Uji manual

### Akun dan alat

Uji awal memakai akun uji M5 di basis data pengembangan dan menghasilkan model **v4**. Uji ulang memakai akun pemilik dan admin sementara di salinan MySQL terpisah dan menghasilkan model **v5**. Akun lama di salinan diberi identitas pengganti dan dinonaktifkan. API, worker dan panel uji memakai jaringan Docker serta penyimpanan artefak terpisah.

Pada uji awal, stok dikurangi sebelum jam jual historis. Untuk memeriksa **UAT-13** pada siang hari, waktu GraphQL di API salinan ditetapkan ke Senin, 14 Desember 2026 pukul **12.00 WIB** melalui `get_sekarang`. Jam laptop, emulator, pelatihan dan transaksi tetap berjalan normal. Bilah status Android menunjukkan waktu pengambilan gambar. Pengganti waktu hanya digunakan selama uji.

### Skenario

Hasil UAT-10 sampai UAT-14 berikut memakai **v5** pada salinan uji. Nomor pada keterangan gambar mengacu ke tabel ini.

| No | Skenario | Hasil yang diharapkan | Status |
|---|---|---|---|
| 1 | **UAT-10** Pilih Latih ulang sekarang di halaman Model dan konfirmasikan | Status berganti dari antre ke berjalan, lalu selesai. Model yang lolos aktif dalam 10 menit. | Lulus |
| 2 | **UAT-11** Bandingkan metrik keseluruhan dan per produk | WAPE model minimal 10% lebih rendah dari pembanding terbaik. Metrik per produk tampil. | Lulus |
| 3 | **UAT-12** Buka simulasi sisa dan kekurangan | Unit dan rupiah tampil untuk tiga metode. Total unit model lebih rendah dari pembanding terbaik. | Lulus |
| 4 | **UAT-10** Buka prediksi di panel dan daftar produk di aplikasi | Tersedia tujuh hari prediksi. Produk yang memakai pembanding dapat dibedakan. | Lulus |
| 5 | Buka detail produk dari P02 | Grafik P03 menampilkan aktual empat minggu dan prediksi tujuh hari. WAPE tampil jika tersedia. | Lulus |
| 6 | **UAT-13** Catat produksi 40 CROISSANT lewat layanan stok panel | CROISSANT belum berisiko. Hanya BAGUETTE yang berisiko. | Lulus |
| 7 | **UAT-13** Catat 38 CROISSANT rusak, lalu muat ulang Stok dan kedua dasbor | CROISSANT ikut berisiko dengan stok 2 dan perkiraan permintaan 6 unit. | Lulus |
| 8 | **UAT-14** Bandingkan Dashboard pemilik dan dasbor panel tanggal 14 Desember | Omzet, jumlah transaksi dan kedua produk berisiko sama. | Lulus |
| 9 | Bandingkan rekomendasi Besok di Dashboard, P02 dan panel | Rekomendasi TRADITIONAL BAGUETTE sama, yaitu 147 unit. | Lulus |
| 10 | Pilih Hari ini di P02 dan panel, lalu tekan Isi dari rekomendasi di Produksi | Angka untuk produk yang diperiksa sama. Form terisi tanpa menyimpan produksi. | Lulus |
| 11 | Buka laporan harian, bulanan dan per jam untuk 17 November–14 Desember | Agregasi dan pola penjualan tampil sesuai rentang tanggal. | Lulus |
| 12 | Periksa laporan sisa untuk rentang yang sama | Jumlah sisa dan nilainya dalam rupiah tampil. | Lulus |

### Aplikasi

| | |
|---|---|
| ![Daftar prediksi per produk](mobile/15-v5-daftar.png) 4. Daftar prediksi per produk | ![Grafik dan tabel detail produk](mobile/16-v5-grafik.png) 5. Grafik dan tabel detail produk |
| ![Stok 40 tanpa tanda risiko](mobile/10-v5-sebelum.png) 6. Stok 40 tanpa tanda risiko | ![Stok 2 dengan selisih −4](mobile/11-v5-risiko.png) 7. Stok 2 dengan selisih −4 |
| ![Dashboard pemilik](mobile/12-v5-dashboard.png) 8. Dashboard pemilik | ![Rekomendasi besok](mobile/13-v5-besok.png) 9. Rekomendasi besok |
| ![Rekomendasi hari ini](mobile/14-v5-hari-ini.png) 10. Rekomendasi hari ini |  |

### Panel

| | |
|---|---|
| ![Pelatihan dalam antrean](panel/18-v5-antre.png) 1a. Pelatihan dalam antrean | ![Pelatihan berjalan](panel/19-v5-berjalan.png) 1b. Pelatihan berjalan |
| ![1c, 2 dan 3. Model aktif, metrik dan simulasi](panel/20-v5-model.png) 1c, 2 dan 3. Model aktif, metrik dan simulasi | ![Metrik per produk](panel/29-v5-metrik-produk.png) 2. Metrik per produk |
| ![Prediksi tujuh hari dan grafik](panel/21-v5-prediksi.png) 4. Prediksi tujuh hari dan grafik | ![Hanya BAGUETTE berisiko](panel/22-v5-sebelum.png) 6. Hanya BAGUETTE berisiko |
| ![7 dan 8. Dua produk berisiko di dasbor](panel/23-v5-dasbor.png) 7 dan 8. Dua produk berisiko di dasbor | ![Rekomendasi besok](panel/24-v5-besok.png) 9. Rekomendasi besok |
| ![Rekomendasi hari ini](panel/25-v5-hari-ini.png) 10a. Rekomendasi hari ini | ![Form Produksi terisi](panel/26-v5-produksi.png) 10b. Form Produksi terisi |
| ![Laporan harian](panel/31-v5-harian.png) 11a. Laporan harian | ![Laporan bulanan](panel/30-v5-bulanan.png) 11b. Laporan bulanan |
| ![Penjualan per jam](panel/27-v5-per-jam.png) 11c. Penjualan per jam | ![Sisa akhir hari](panel/28-v5-sisa.png) 12. Sisa akhir hari |

### Pengujian awal dengan model v4

Bukti awal mencatat kondisi di basis data pengembangan. Pada v5, awal rentang untuk menentukan kelayakan produk mengikuti tanggal prediksi pertama dengan memperhitungkan jeda dua hari. Angka prediksi kedua versi dapat berbeda. Perbandingan aplikasi dan panel untuk UAT-14 menggunakan v5 di kedua sisi.

<details>
<summary>Aplikasi dan panel pada uji awal (26 tangkapan layar)</summary>

**Aplikasi**

| | |
|---|---|
| ![Rekomendasi besok](mobile/01-rekomendasi-besok.png) Rekomendasi besok | ![Rekomendasi hari ini](mobile/02-rekomendasi-hari-ini.png) Rekomendasi hari ini |
| ![Prediksi tujuh hari](mobile/03-prediksi-7-hari.png) Prediksi tujuh hari | ![Detail produk](mobile/04-detail-prediksi.png) Detail produk |
| ![Stok sebelum penyesuaian](mobile/05-uat13-stok-sebelum.png) Stok sebelum penyesuaian | ![Risiko setelah penyesuaian](mobile/06-uat13-stok-berisiko.png) Risiko setelah penyesuaian |
| ![Produk berisiko di Dashboard](mobile/07-uat13-dashboard-berisiko.png) Produk berisiko di Dashboard | ![Struk kasir Rp41.000](mobile/08-uat14-struk-kasir.png) Struk kasir Rp41.000 |
| ![Dashboard setelah penjualan](mobile/09-uat14-dashboard.png) Dashboard setelah penjualan |  |

**Panel**

| | |
|---|---|
| ![Dasbor awal](panel/01-dashboard.png) Dasbor awal | ![Konfirmasi pelatihan](panel/02-uat10-konfirmasi.png) Konfirmasi pelatihan |
| ![Antrean pelatihan](panel/03-uat10-antre.png) Antrean pelatihan | ![Pelatihan berjalan](panel/04-uat10-berjalan.png) Pelatihan berjalan |
| ![Hasil evaluasi dan simulasi](panel/05-uat10-12-model.png) Hasil evaluasi dan simulasi | ![Rekomendasi besok](panel/06-rekomendasi-besok.png) Rekomendasi besok |
| ![Rekomendasi hari ini](panel/07-rekomendasi-hari-ini.png) Rekomendasi hari ini | ![Prediksi tujuh hari](panel/08-prediksi-7-hari.png) Prediksi tujuh hari |
| ![Pengaturan prediksi](panel/09-pengaturan.png) Pengaturan prediksi | ![Laporan mingguan](panel/10-laporan.png) Laporan mingguan |
| ![Isi dari rekomendasi](panel/11-produksi-isi-dari-rekomendasi.png) Isi dari rekomendasi | ![Konfirmasi penggantian isian](panel/12-produksi-konfirmasi-ganti.png) Konfirmasi penggantian isian |
| ![Produksi 40 CROISSANT](panel/13-uat13-produksi-croissant-40.png) Produksi 40 CROISSANT | ![Penyesuaian 30 unit rusak](panel/14-uat13-penyesuaian-rusak-30.png) Penyesuaian 30 unit rusak |
| ![Risiko habis di dasbor](panel/15-uat13-dashboard-berisiko.png) Risiko habis di dasbor | ![Dasbor setelah penjualan](panel/16-uat14-dashboard.png) Dasbor setelah penjualan |
| ![Pengembalian stok](panel/17-pengembalian-stok.png) Pengembalian stok |  |

</details>

## C. Hasil pelatihan dan pemeriksaan di basis data

Angka pada bagian ini berasal dari [hasil worker v5](hasil-worker.json), tabel `model_versi` dan `prediksi`, serta perhitungan layanan pada salinan uji. [Hasil pengujian M2](../m2/README.md) menjadi acuan untuk metode evaluasi.

### Data latih dan transaksi uji

- Pelatihan pagi mengecualikan 14 Desember karena penjualan hari itu belum selesai. Dari transaksi sebelumnya, saringan nomor membuang `UJI-20261213230109`. Tidak ada transaksi akun uji lain sebelum batas tersebut. `DATA_LATIH_APLIKASI_MULAI` kosong.
- Pada basis data pengembangan, pemeriksaan terpisah atas transaksi sampai 14 Desember menemukan 1 nomor uji dan 4 transaksi akun uji. Tiga transaksi berasal dari [M4](../m4/README.md) dan satu lagi dari struk uji M5, yaitu `TRX-20261214-135742` senilai Rp41.000. Tes sintetis juga memeriksa saringan tanggal awal penggunaan aplikasi. Setiap transaksi dihitung sekali pada saringan pertama yang cocok.
- Tanggal impor tetap. Setelah penyaringan, 12–13 Desember dianggap hari tutup karena tidak ada transaksi. Sesuai PRD 5.1, deret menyimpan nilai kosong pada keduanya. LightGBM menerima lag kosong. *Seasonal naive* mencoba 14, 21, lalu 28 hari ke belakang jika lag 7 kosong, kemudian memakai rata-rata 7 hari buka bila perlu. Prediksi pertama jatuh pada 14 Desember. Pelatihan setelah toko selesai berjualan memulai prediksi dari besok.
- Untuk demo dengan jeda panjang, data impor pada **salinan demo** dapat didekatkan dengan kelipatan 7 hari setelah meninjau `python -m scripts.geser_data_impor --dry-run`. Jeda panjang mengurangi ketersediaan lag. Tidak ada pergeseran data untuk hasil ini.

### UAT-10 dan waktu pelatihan

Model v5 pada salinan uji memiliki id 27. Worker menyimpan model ke `backend/artifacts/model_v27.joblib`. Nama berkas memakai id basis data, sedangkan label v5 mengikuti urutan pelatihan.

- Waktu mulai 07.08.03 dan selesai 07.08.59 WIB. Selisih waktu 56 detik mencakup pemuatan pustaka. Durasi internal 54,3 detik. Keduanya memenuhi batas 10 menit.
- Periode uji 17 Oktober–11 Desember 2026. Sebanyak 52 produk memenuhi syarat **sebelum** uji untuk menghindari kebocoran data. Tabel Model mencatat 29.936 pasangan produk dan hari berisi data untuk kelompok ini.
- Untuk prediksi aktual, syarat penjualan pada sedikitnya separuh hari buka dihitung ulang dari 56 hari kalender sebelum 14 Desember. Ada 53 produk LightGBM dan 94 produk pembanding rata-rata 7 hari. Pembanding operasional dipilih dari validasi. Produk yang baru memenuhi syarat memakai simpangan galat pembanding jika galat model belum tersedia.
- Tanggal 14–20 Desember masing-masing berisi 147 baris. Sebelum dan sesudah pelatihan terdapat 1.029 baris dengan rentang id yang sama, 3.088–4.116. Semua baris kini mengacu ke versi uji yang baru.

### UAT-11 dan KS-1 (ketepatan prediksi)

| Metode | WAPE | MAE (unit) | Bias |
|---|---:|---:|---:|
| LightGBM | 24,42% | 3,3972 | −0,28% |
| *Seasonal naive* | 36,51% | 5,0796 | +12,81% |
| Rata-rata 7 hari | 38,55% | 5,3637 | +12,79% |

Setiap metode dievaluasi atas 18.564 pasangan prediksi dan aktual dengan horizon 1–7 hari pada kelompok uji. WAPE sistem yang mencakup produk pembanding adalah 27,24%. Angka KS-1 berasal dari kelompok model sesuai metode evaluasi M2.

WAPE LightGBM **33,12% lebih rendah** daripada *seasonal naive*, pembanding terbaik untuk KS-1.

### UAT-12 dan KS-2 (sisa dan kekurangan)

Simulasi menggunakan faktor pengaman 0,5 dan galat yang tersedia sebelum setiap tanggal simulasi.

| Metode | Sisa | Kurang | Total unit | Nilai sisa | Nilai kurang | Nilai total |
|---|---:|---:|---:|---:|---:|---:|
| LightGBM | 10.031 | 2.241 | 12.272 | Rp337.904.500 | Rp69.492.500 | Rp407.397.000 |
| *Seasonal naive* | 17.769 | 1.853 | 19.622 | Rp556.604.000 | Rp61.181.500 | Rp617.785.500 |
| Rata-rata 7 hari | 15.449 | 2.497 | 17.946 | Rp480.305.000 | Rp75.466.500 | Rp555.771.500 |

LightGBM mengurangi total sisa dan kekurangan sebanyak **5.674 unit (31,62%)** dibanding rata-rata 7 hari, pembanding terbaik untuk KS-2. *Seasonal naive* menghasilkan kekurangan paling kecil, tetapi sisanya paling banyak. Simulasi memakai harga jual. Nilai total tidak menyatakan laba atau biaya yang dihemat. Permintaan setelah stok habis tidak tercatat sehingga kekurangan aktual mungkin lebih besar.

### UAT-13 dan risiko habis

Profil jam memakai jumlah unit per jam dan hari dalam seminggu dari 56 hari kalender terakhir yang berakhir pada tanggal data latih terakhir. Cara ini mengikuti pola jam jual historis serta jeda siang tanpa pengaturan tambahan. Untuk Senin pukul 12.00 tersisa 23,1268% penjualan harian. Perhitungan CROISSANT adalah 22,3865 × 0,231268 ≈ 5,1773 unit, dibulatkan ke atas menjadi 6.

| Produk | Stok setelah penyesuaian | Perkiraan sampai tutup | Selisih | Aplikasi dan panel |
|---|---:|---:|---:|---|
| CROISSANT | 2 | 6 | −4 | Berisiko habis |
| BAGUETTE | 4 | 5 | −1 | Berisiko habis |

Produk dengan stok nol ditandai Habis. Tabel risiko hanya memuat produk yang masih memiliki stok.

### UAT-14 dan kesamaan angka aplikasi dengan panel

Dashboard dan laporan menghitung semua transaksi lunas. Pada 14 Desember ada tiga transaksi M4 senilai Rp117.500 dan satu transaksi M5 senilai Rp41.000. Transaksi ini tetap muncul di dasbor hari ini meskipun dikecualikan dari pelatihan. Pengujian ulang memakai empat transaksi yang sama.

| Pemeriksaan | Hasil |
|---|---|
| Dashboard pemilik P01 dan dasbor panel | Omzet Rp158.500, 4 transaksi tunai, transaksi terakhir pukul 06.18 WIB. Kedua daftar risiko sama. Panel juga mencatat rata-rata Rp39.625. |
| Hari ini di P02, panel dan form Produksi | TRADITIONAL BAGUETTE 151, CROISSANT 33, PAIN AU CHOCOLAT 32. Tombol Isi dari rekomendasi mengisi 86 produk sebanyak 548 unit. Form tidak disimpan. |
| Besok di P02 dan panel | TRADITIONAL BAGUETTE 147, COUPE 33, CROISSANT 33. Angka pertama juga terlihat di P01. |
| Laporan harian, bulanan, per jam dan sisa di panel | Filter 17 November–14 Desember. Bagian November mencakup 13 hari buka dan omzet Rp173.619.000. Sisa sepanjang rentang 19 unit senilai Rp397.000. |
| Laporan 1 Januari–31 Desember 2026 di GraphQL internal | Rp5.167.926.001 dari 71.311 transaksi. Jumlah omzet per produk sama dengan total. |

## Penjelasan singkat

- Worker memeriksa jadwal dan antrean setiap 5 detik. Jadwal bawaan pukul 23.00 WIB. Indeks unik mencegah antrean ganda dan permintaan kedua mendapat respons 409. Kunci MySQL mencegah dua worker melatih model bersamaan.
- Bila WAPE model baru lebih tinggi daripada pembanding terbaik, worker mempertahankan versi lama dan mencatat alasannya. API membaca prediksi yang tersimpan di MySQL tanpa memuat berkas model.
- Form Produksi meminta rekomendasi dari `GET /internal/rekomendasi`. Aplikasi memakai GraphQL. Keduanya memakai rumus dan layanan rekomendasi yang sama.
- Flutter memakai `fl_chart` karena satu paket Dart berlisensi MIT ini mendukung grafik batang dan garis. Grafik detail memakai garis padat untuk aktual 28 hari, garis putus-putus untuk prediksi, pemisah hari ini dan celah pada hari tutup.

## Catatan

- **Pemuatan Dashboard.** Tab tersembunyi sebelumnya memuat rekomendasi dan risiko saat login. Kini tab lain dibuat saat pertama dibuka. Log API setelah login dan tes widget memastikan P01 memicu satu `POST /graphql`. Tautan ke Riwayat, navigasi bawah, dan keranjang antartab tetap berfungsi dalam tes widget.
- **Pemilihan tanggal.** Filament sempat merender tabel lama setelah tombol pergantian hari ditekan. Skema konten kini dibangun ulang setelah perubahan. Pengujian melalui tombol menghasilkan 147 → 151 → 147 saat memilih Besok → Hari ini → Besok.
- **Produk tanpa penjualan.** Produk baru tetap mendapat tujuh hasil pembanding nol dan dapat dibuka dari daftar. Grafik memakai batas atas positif walau semua titik nol.
- **Omzet besar.** Tipe GraphQL `Rupiah` mempertahankan bilangan bulat JSON ketika omzet melebihi 2.147.483.647.
- **Ekspor CSV.** US-29 dijadwalkan pada M7.
- **Kondisi akhir.** Setelah pengujian ulang, emulator ditutup dan lingkungan sementara dihapus bersama akun uji siang dan artefak v5. Di basis data utama, v4 tetap aktif. Akun uji M4 dan M5 nonaktif. Stok CROISSANT 0 dan BAGUETTE 4. Transaksi uji yang dirujuk kartu stok tetap tersimpan. Proses worker utama sudah menjalankan kode terbaru untuk jadwal berikutnya.

## Lingkungan uji

- Docker Compose dengan MySQL 8.4, API FastAPI, worker Python dan panel Filament 5. Waktu aplikasi menggunakan WIB.
- Data impor M2 terdiri dari 147 produk dan 135.685 transaksi tanggal 15 Maret 2025 sampai 11 Desember 2026. Sumbernya adalah *French bakery daily sales* oleh Matthieu Gimbert di [Kaggle](https://www.kaggle.com/datasets/matthieugimbert/french-bakery-daily-sales) untuk penggunaan akademik. Berkas CSV dan bobot model tidak disertakan.
- Emulator Android `Ponsel_Emulator` (API 36, 1080×2400) dijalankan berjendela dengan `-gpu host`.
- Chrome lewat Playwright untuk panel.
