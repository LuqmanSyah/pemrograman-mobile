# Pengujian M3: data master dan stok

Tahap M3 mencakup halaman panel untuk kategori dan produk (US-04, US-05), pencatatan stok dari panel (US-15 sampai US-18), layanan penulis stok `LayananStok`, dan penyimpanan bersama foto produk yang disajikan API di `/media`. Pengujian dilakukan pada 13 Desember 2026 terhadap stack Docker Compose (MySQL 8.4, API, panel) yang berisi data impor M2.

## Ringkasan hasil

| Jenis uji | Alat | Hasil |
|---|---|---|
| Fitur panel admin (M1 + M3) | PHPUnit + Livewire, MySQL compose dalam `DatabaseTransactions` | 69 lulus (363 asersi); 53 di antaranya tes baru M3 |
| Unit dan integrasi API (M1 + M2 + M3) | pytest, SQLite in-memory | 66 lulus; 3 tes baru untuk `/media` |
| Uji manual panel | Chrome headless 1440×900 (Playwright) | 15 skenario sesuai harapan |
| **UAT-03** (produksi 10, jual 3, sisa 7) | Panel + skrip data uji | **Lulus**: stok 0; kartu stok 10, 7, 0 |
| **KS-3** (saldo kartu stok = stok produk) | Tes otomatis + kartu stok | **Terjaga** di semua skenario; halaman Kartu stok memperingatkan bila tidak sama |
| NFR-07 di panel (stok tidak negatif) | Tes otomatis + uji manual | Ditolak di form, di layanan setelah baris dikunci, dan oleh `CHECK` MySQL |

## A. Uji otomatis

Perintah: `docker compose exec -T admin php artisan test` dan `pytest` dari `backend/`.

| Berkas | Tes | Isi |
|---|---|---|
| `tests/Feature/LayananStokTest.php` | 12 | Produksi satu dan banyak produk; penyesuaian rusak dan koreksi; **percobaan stok negatif** ditolak tanpa mengubah stok maupun kartu stok; stok boleh tepat 0; satu baris gagal membatalkan semua baris; produk yang tidak ada; aturan jenis dan tanda jumlah; `CHECK (stok >= 0)` MySQL; rangkaian UAT-03 dengan saldo 10, 7, 0 |
| `tests/Feature/KategoriResourceTest.php` | 8 | Buat (urutan terakhir sebelum "Belum dikategorikan"), nama unik, ubah nama, ubah urutan dengan menyeret, nonaktifkan, hapus kategori kosong, kategori berproduk tidak bisa dihapus |
| `tests/Feature/ProdukResourceTest.php` | 15 | Buat produk dengan stok awal 0; `stok` tidak bisa diisi massal; validasi nama, harga, umur simpan; harga berpemisah ribuan; ubah harga dan nonaktifkan; foto persegi tersimpan sebagai `produk/<nama>.png`; foto tidak persegi, lebih dari 2 MB, dan bukan gambar ditolak; foto lama terhapus; tab Nonaktif; aksi massal Ubah kategori; hapus hanya untuk produk tanpa riwayat |
| `tests/Feature/HalamanStokTest.php` | 17 | Semua halaman stok terbuka; Produksi (banyak baris, jumlah > 0, produk ganda, produk nonaktif); Penyesuaian (rusak, koreksi tambah/kurang, alasan wajib, stok negatif, daftar hanya berisi penyesuaian); Sisa akhir hari (isi daftar, simpan, sisa melebihi stok, stok berubah setelah halaman dibuka); Kartu stok (UAT-03, saldo awal dari sebelum rentang, peringatan KS-3) |
| `tests/Feature/KategoriContohSeederTest.php` | 1 | Seeder memindahkan produk impor tanpa menimpa pilihan admin dan aman diulang |
| `backend/tests/test_media.py` | 3 | Foto disajikan dari path relatif dengan tipe yang benar, berkas tidak ada dibalas 404, path tidak bisa keluar dari folder media |

## B. Uji manual panel

Uji manual memakai akun panel uji sementara bernama "Admin Uji", yang dihapus setelah pengujian. Karena itu kolom pencatat di kartu stok berisi "Admin Uji".

Sebelum uji, `KategoriContohSeeder` dijalankan sekali ke basis data:

```text
docker compose exec admin php artisan db:seed --class=KategoriContohSeeder
146 produk dikategorikan; 1 produk masih "Belum dikategorikan".
```

| No | Skenario | Hasil yang diharapkan | Status |
|---|---|---|---|
| 1 | Buka Kategori | Enam kategori contoh dan "Belum dikategorikan" beserta jumlah produknya | Lulus |
| 2 | Tekan Ubah urutan | Pegangan seret muncul di setiap baris | Lulus |
| 3 | Buka Produk | Foto pengganti untuk produk tanpa foto, harga format `Rp17.000`, umur simpan | Lulus |
| 4 | Pilih TRIANGLES (satu-satunya yang belum dikategorikan), aksi massal **Ubah kategori** ke Pastri | Notifikasi "Kategori 1 produk diubah"; tanda "Belum dikategorikan" hilang | Lulus |
| 5 | Buat produk "Roti Uji M3" dengan foto JPEG 900×600 | Foto dipotong di tengah menjadi 600×600 sebelum dikirim; produk tersimpan dengan stok 0 | Lulus |
| 6 | Buka foto lewat API: `GET localhost:8000/media/produk/<nama>.jpg` | 200 `image/jpeg`, isi sama persis dengan berkas di panel | Lulus |
| 7 | Ubah harga produk uji menjadi 13.000 dan nonaktifkan (bagian panel UAT-02) | Tersimpan; produk tampil di tab Nonaktif dengan harga Rp13.000 | Lulus |
| 8 | Produksi CROISSANT 10 dan PAIN AU CHOCOLAT 6 dalam satu form | Ringkasan "2 produk · 16 pcs"; stok 10 dan 6; panel Produksi terakhir terisi | Lulus |
| 9 | Jual 3 CROISSANT tunai lewat [`jual-tunai-uji.sql`](jual-tunai-uji.sql) | Transaksi `UJI-20261213230109`; stok CROISSANT 7 | Lulus |
| 10 | Koreksi kurang 10 untuk PAIN AU CHOCOLAT (stok 6) | Ditolak; pratinjau memperingatkan stok negatif; stok dan kartu stok tidak berubah | Lulus |
| 11 | Penyesuaian rusak 1 untuk PAIN AU CHOCOLAT dengan alasan | Pratinjau "Stok 6 → 5"; tersimpan dengan alasan dan nama admin | Lulus |
| 12 | Buka Sisa akhir hari | CROISSANT 7 dan PAIN AU CHOCOLAT 5, jumlah sisa terisi sama dengan stok, total 12 unit · Rp253.500 | Lulus |
| 13 | Simpan sisa | "2 produk · 12 unit dicatat sebagai sisa"; daftar kosong karena stok sudah 0 | Lulus |
| 14 | Kartu stok CROISSANT dan PAIN AU CHOCOLAT | Saldo 10 → 7 → 0 dan 6 → 5 → 0; saldo akhir 0 sama dengan stok; tanpa peringatan | Lulus |
| 15 | Hapus produk uji, lalu buka Ubah CROISSANT | Produk uji dan fotonya terhapus; CROISSANT tidak menampilkan tombol Hapus | Lulus |

| | |
|---|---|
| ![Kategori](panel/01-kategori.png) 1. Daftar kategori | ![Ubah urutan](panel/02-kategori-ubah-urutan.png) 2. Mode ubah urutan |
| ![Buat kategori](panel/03-kategori-buat.png) Form buat kategori | ![Daftar produk](panel/04-produk-daftar.png) 3. Daftar produk |
| ![Pilih TRIANGLES](panel/05-produk-pilih-triangles.png) 4a. TRIANGLES masih "Belum dikategorikan" | ![Menu massal](panel/06-produk-menu-massal.png) 4b. Menu aksi massal |
| ![Modal ubah kategori](panel/07-produk-ubah-kategori-modal.png) 4c. Memilih kategori baru | ![Kategori diubah](panel/08-produk-kategori-diubah.png) 4d. TRIANGLES pindah ke Pastri |
| ![Buat produk berfoto](panel/09-produk-buat-dengan-foto.png) 5a. Foto 900×600 dipotong persegi | ![Produk dibuat](panel/10-produk-dibuat.png) 5b. Produk tersimpan |
| ![Produk uji berfoto](panel/11-produk-uji-berfoto.png) 5c. Foto tampil di daftar | ![Ubah produk](panel/12-produk-ubah.png) 7a. Halaman Ubah produk dengan Ringkasan |
| ![Tab nonaktif](panel/13-produk-tab-nonaktif.png) 7b. Harga baru, produk nonaktif | ![Produksi kosong](panel/14-produksi-kosong.png) 8a. Form Produksi |
| ![Produksi terisi](panel/15-produksi-terisi.png) 8b. Dua baris produksi | ![Produksi tersimpan](panel/16-produksi-tersimpan.png) 8c. Produksi tersimpan |
| ![Penyesuaian kosong](panel/17-penyesuaian-kosong.png) Daftar penyesuaian masih kosong | ![Ditolak browser](panel/18-penyesuaian-stok-negatif-ditolak.png) 10a. Ditolak validasi browser |
| ![Ditolak server](panel/18b-penyesuaian-ditolak-server.png) 10b. Ditolak validasi server | ![Form rusak](panel/19-penyesuaian-rusak-form.png) 11a. Penyesuaian rusak |
| ![Penyesuaian tersimpan](panel/20-penyesuaian-tersimpan.png) 11b. Penyesuaian tersimpan | ![Sisa akhir hari](panel/21-sisa-akhir-hari.png) 12. Sisa akhir hari |
| ![Sisa tersimpan](panel/22-sisa-tersimpan.png) 13. Sisa tersimpan | ![Kartu stok CROISSANT](panel/23-kartu-stok-croissant.png) 14a. Kartu stok CROISSANT (UAT-03) |
| ![Kartu stok PAIN AU CHOCOLAT](panel/24-kartu-stok-pain-au-chocolat.png) 14b. Kartu stok PAIN AU CHOCOLAT | ![Stok akhir](panel/25-produk-stok-akhir.png) Stok CROISSANT 0 di daftar produk |
| ![Hapus produk uji](panel/26-produk-uji-hapus-konfirmasi.png) 15a. Konfirmasi hapus produk uji | ![CROISSANT tanpa Hapus](panel/27-croissant-tidak-bisa-dihapus.png) 15b. CROISSANT hanya bisa dinonaktifkan |

## C. UAT-03 di basis data

Endpoint `POST /transaksi` baru dibuat di M4. Karena itu penjualan tunai ditulis lewat skrip [`jual-tunai-uji.sql`](jual-tunai-uji.sql) dengan urutan yang sama seperti rancangan API (DESAIN-TEKNIS 6.1): kunci baris produk, simpan transaksi dan item, kurangi stok, lalu tambah satu baris kartu stok, semuanya dalam satu transaksi.

```bash
docker compose exec -T mysql sh -c 'mysql -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" "$MYSQL_DATABASE"' \
  < docs/pengujian/m3/jual-tunai-uji.sql
```

Isi `pergerakan_stok` setelah skenario 8 sampai 13:

| Produk | Jenis | Jumlah | Saldo | Referensi |
|---|---|---:|---:|---|
| CROISSANT | produksi | +10 | 10 | Admin Uji |
| PAIN AU CHOCOLAT | produksi | +6 | 6 | Admin Uji |
| CROISSANT | penjualan | −3 | 7 | UJI-20261213230109 |
| PAIN AU CHOCOLAT | penyesuaian (rusak) | −1 | 5 | Admin Uji · Jatuh saat dipajang |
| CROISSANT | penyesuaian (sisa) | −7 | **0** | Admin Uji · Sisa akhir hari |
| PAIN AU CHOCOLAT | penyesuaian (sisa) | −5 | **0** | Admin Uji · Sisa akhir hari |

`produk.stok` kedua produk bernilai 0, sama dengan saldo terakhir masing-masing (KS-3). Percobaan koreksi kurang di skenario 10 tidak menambah baris apa pun.

## Penjelasan singkat

- **Satu pintu penulisan stok.** Semua halaman stok memanggil `LayananStok`. Layanan ini mengunci baris produk terurut id, memeriksa stok setelah baris terkunci, lalu mengubah `produk.stok` dan menambah satu baris kartu stok berisi saldo baru dan nama admin, dalam satu transaksi. Kolom `stok` tidak bisa diisi dari form produk.
- **Stok negatif ditolak tiga lapis.** Form membatasi jumlah dengan stok yang terlihat (skenario 10). Layanan memeriksa ulang setelah baris terkunci, karena stok bisa berubah oleh penjualan setelah form dibuka. Lapis ini diuji dengan menjual produk di tengah pengisian Sisa akhir hari: tidak ada yang tersimpan, dan admin diminta memeriksa daftar yang dimuat ulang. Terakhir, `CHECK (stok >= 0)` di MySQL.
- **Foto dipotong di browser, diperiksa di server.** Filament memotong gambar persegi dan mengecilkannya ke 600×600 sebelum diunggah (skenario 5). Server panel tetap menolak berkas yang tidak persegi, lebih dari 2 MB, atau bukan JPG/PNG/WebP. Basis data menyimpan path relatif `produk/<nama acak>.jpg`, dan API menyajikannya di `/media/<path>` dari folder yang di-mount *read-only*.
- **Kategori produk impor.** Seeder memindahkan 146 produk impor ke enam kategori contoh berdasarkan daftar nama dataset yang ditulis eksplisit. Satu produk yang tidak dikenali (TRIANGLES) dipindahkan dengan aksi massal (skenario 4). Fitur `kategori_id` pada model ML kini punya nilai yang bermakna (keterbatasan nomor 4 di laporan M2).
- **Isi dari rekomendasi ditunda ke M5**, bersama perhitungan rekomendasi di backend (DESAIN-TEKNIS 6.2).

## Catatan

- Pesan penolakan pertama di skenario 10 berasal dari validasi bawaan browser, yang memakai bahasa browser (Inggris di Chrome uji). Tangkapan 10b diambil dengan validasi browser dimatikan untuk menunjukkan pesan server berbahasa Indonesia.
- Transaksi uji `UJI-20261213230109` (3 CROISSANT, lunas) tetap ada di basis data, karena kartu stok merujuknya. Transaksi berawalan `UJI-` dan transaksi uji M4 perlu dikecualikan dari data latih saat worker dibuat di M5.

## Lingkungan uji

- Docker Compose: MySQL 8.4 (zona waktu +07:00), API FastAPI di port 8000 dengan `./admin/storage/app/public` di-mount ke `/media`, panel Filament 5 (FrankenPHP) di port 8080.
- Data: hasil impor M2 (147 produk, 135.685 transaksi), lalu `KategoriContohSeeder`.
- Chrome 1440×900 headless lewat Playwright, tema terang.
