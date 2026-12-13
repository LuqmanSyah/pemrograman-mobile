# Dokumen Desain Teknis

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

Dokumen ini menerjemahkan PRD menjadi rancangan teknis: arsitektur dan susunan layanan, rancangan basis data (ERD, tipe kolom, indeks, aturan integritas), autentikasi, kontrak API REST dan GraphQL, alur proses penting, serta struktur MVVM aplikasi Android. Bagian yang sudah dibangun pada tahap M1 ditulis sesuai kodenya. Bagian tahap berikutnya ditulis sebagai rancangan dan diperbarui bila implementasinya berubah.

### 1.2 Rujukan

- [BRD](BRD.md) dan [PRD](PRD.md) sistem ini. Nomor US, NFR, KS, dan bagian PRD di dokumen ini merujuk ke kedua dokumen tersebut.
- [Wireframe dan panduan gaya](wireframe/) (kode layar M01–M10, P01–P07, W01–W18).
- Modul praktikum dosen pertemuan 8–14 di [materi/](materi/).

### 1.3 Teknologi

| Lapisan | Teknologi |
| --- | --- |
| Aplikasi Android | Flutter 3.47 (Dart), `provider`, `http`, `flutter_secure_storage`; Android 8.0 (API 26) ke atas |
| API | Python 3.12, FastAPI 0.142, Strawberry GraphQL, SQLAlchemy 2.1, Alembic 1.20, PyJWT, pwdlib (Argon2) |
| Model prediksi | pandas, NumPy, scikit-learn, LightGBM, joblib |
| Panel admin | PHP 8.4, Laravel 13, Filament 5 (Livewire 4), FrankenPHP |
| Basis data | MySQL 8.4 |
| Pembayaran | Midtrans Snap (sandbox) |
| Lingkungan | Docker Compose |

## 2. Arsitektur Sistem

### 2.1 Komponen

```mermaid
flowchart LR
    subgraph Klien
        HP["Aplikasi Android<br/>Flutter MVVM"]
        BR["Browser admin"]
    end

    subgraph DC["Docker Compose"]
        API["api<br/>FastAPI: REST + GraphQL"]
        WK["worker<br/>pelatihan model dan tugas terjadwal"]
        ADM["admin<br/>Laravel + Filament"]
        DB[("mysql<br/>MySQL 8.4")]
        ADR["adminer<br/>(pengembangan)"]
        FOTO[/"penyimpanan foto produk"/]
        ART[/"berkas model (joblib)"/]
    end

    MT["Midtrans sandbox"]

    HP -- "REST: login, katalog, transaksi" --> API
    HP -- "GraphQL: dashboard, prediksi" --> API
    HP -- "halaman Snap (WebView)" --> MT
    BR --> ADM
    ADM -- "Eloquent (baca/tulis)" --> DB
    ADM -- "POST /internal/model/latih" --> API
    ADM -- "unggah foto" --> FOTO
    API --> DB
    API -- "sajikan /media" --> FOTO
    API -- "Snap, cek status, batal" --> MT
    MT -- "notifikasi pembayaran" --> API
    WK --> DB
    WK --> ART
    API -. "baca model aktif" .-> ART
    ADR --> DB
```

| Komponen | Tanggung jawab | Tahap |
| --- | --- | --- |
| **Aplikasi Android** | Layar kasir dan pemilik. Semua data diambil dari API; aplikasi tidak menyimpan data domain selain sesi login dan keranjang yang sedang disusun | M1 (login, profil), M4–M6 |
| **API (FastAPI)** | Satu-satunya pintu aplikasi ke data. REST untuk operasi tulis dan alur kasir, GraphQL untuk bacaan bertingkat (PRD 3.2). Menjalankan migrasi Alembic saat container mulai | M1 (auth, health), M4–M6 |
| **Worker** | Proses terpisah dari API (PRD 5.10): pelatihan model terjadwal dan atas permintaan panel, perhitungan prediksi 7 hari, pemeriksaan pembayaran Midtrans yang menggantung (US-14 KP 4) | M5, M6 |
| **Panel admin (Filament)** | Data master, stok, transaksi, laporan, model, pengaturan. Membaca dan menulis tabel domain langsung lewat model Eloquent (pola modul pertemuan 12) | M1 (login, pengguna), M3, M5, M7 |
| **MySQL** | Satu basis data untuk semua tabel. Tabel domain milik Alembic, tabel internal panel milik migrasi Laravel | M1 |
| **Adminer** | Melihat isi basis data selama pengembangan; tidak ikut di compose produksi | M1 |

Panel dan API sama-sama menulis ke tabel domain. Supaya aturan bisnis tidak terpecah, pembagiannya tegas:

- **API** menulis transaksi, item, pembayaran, dan pergerakan stok dari penjualan (alur kasir dan Midtrans).
- **Panel** menulis data master (produk, kategori, pengguna, pengaturan) serta pergerakan stok dari produksi, penyesuaian, sisa akhir hari, dan pembatalan transaksi.
- **Worker** menulis `model_versi` dan `prediksi`.
- Setiap penulisan stok, dari mana pun, memakai aturan yang sama (bagian 6.2): kunci baris produk, ubah `produk.stok`, tambah satu baris `pergerakan_stok` dengan saldo baru, dalam satu transaksi basis data.

### 2.2 Layanan Docker Compose

Berkas `docker-compose.yml` (pengembangan) berisi layanan berikut. Layanan `worker` ditambahkan di M5, dan `docker-compose.prod.yml` (dengan Nginx dan tanpa Adminer) di M7.

| Layanan | Image / build | Port laptop | Volume | Bergantung pada |
| --- | --- | --- | --- | --- |
| `mysql` | `mysql:8.4`, `--default-time-zone=+07:00` | 3307 | `mysql_data` | — |
| `api` | `./backend`, uvicorn `--reload` | 8000 | `./backend:/code`, `./data:/data:ro` (dataset untuk skrip impor), `./admin/storage/app/public:/media:ro` (foto produk) | `mysql` sehat |
| `admin` | `./admin`, FrankenPHP, uid 1000 | 8080 | `./admin:/app`, `/app/vendor` | `mysql` dan `api` sehat |
| `adminer` | `adminer:5` | 8081 | — | `mysql` |
| `worker` (M5) | `./backend` dengan paket ML, perintah `python -m app.worker` | — | `./backend:/code` | `api` sehat |

Urutan start dijaga dengan *healthcheck*: `api` baru sehat setelah `alembic upgrade head` selesai dan `GET /health` berhasil menjalankan `SELECT 1`, sehingga panel tidak pernah berjalan dengan skema yang belum lengkap. Skrip mulai panel (`admin/docker/start.sh`) memeriksa format `APP_KEY`, menunggu tabel `users` ada, lalu menjalankan migrasi Laravel, *seeder* admin pertama, dan server.

**Penyimpanan bersama** (M3). Foto produk diunggah panel ke disk `public` Laravel (`admin/storage/app/public/produk/`). Folder yang sama di-*mount* *read-only* ke container `api` di `/media`, lalu FastAPI menyajikannya dengan `StaticFiles` di path `/media` (folder diatur lewat `MEDIA_DIR`, bawaan `/media`). Pembagian tugasnya:

- **Memotong dan mengecilkan: browser.** Komponen `FileUpload` Filament (FilePond) memotong gambar menjadi persegi di tengah dan mengecilkannya ke 600 × 600 piksel sebelum dikirim, sehingga container panel tidak butuh ekstensi GD atau Imagick.
- **Memeriksa: server panel.** Livewire memvalidasi ulang berkas yang diterima: tipe MIME JPG/PNG/WebP, ukuran paling besar 2 MB, dan rasio 1:1 (aturan `dimensions`). Berkas yang lolos tanpa dipotong browser tetap ditolak.
- **Menyimpan: panel.** Nama berkas dibuat acak oleh Livewire (ekstensi asli dipertahankan), jadi nama dari pengguna tidak pernah dipakai. Observer model `Produk` menghapus berkas lama saat foto diganti atau dihapus, dan saat produk dihapus.
- **Menyajikan: dua jalur.** Panel menampilkan foto lewat `/storage` (tautan `public/storage` dibuat `start.sh`); aplikasi Android mengambilnya dari API.

Basis data hanya menyimpan path relatif terhadap akar disk, mis. `produk/01JF3ABC....webp`. API membentuk URL dengan `<alamat API>/media/<produk.foto>`, dan `GET /produk` (M4) membalas URL lengkap itu sebagai `foto_url`, atau `null` bila produk tidak berfoto. Berkas model joblib disimpan worker di `backend/artifacts/` (tidak di-*commit*).

### 2.3 Konfigurasi dan Rahasia

Semua rahasia ada di `project/.env` yang tidak masuk repositori (NFR-05). Contoh lengkapnya di `.env.example`.

| Variabel | Dipakai oleh | Keterangan |
| --- | --- | --- |
| `MYSQL_ROOT_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_USER`, `MYSQL_PASSWORD` | mysql, api, admin | Kredensial basis data |
| `JWT_SECRET` | api | Kunci tanda tangan JWT; di produksi wajib diganti dan minimal 32 karakter (API menolak berjalan bila tidak) |
| `ACCESS_TOKEN_MENIT`, `REFRESH_TOKEN_HARI` | api | Umur token, bawaan 15 menit dan 7 hari |
| `INTERNAL_TOKEN` | api, admin | Token layanan untuk `/internal/*` yang dipanggil panel |
| `CORS_ORIGINS` | api | Kosong secara bawaan; aplikasi Android tidak butuh CORS |
| `ADMIN_APP_KEY` | admin | `APP_KEY` Laravel, format `base64:` + 32 bita |
| `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD` | admin | Akun panel pertama (US-03 KP 2) |
| `MIDTRANS_SERVER_KEY`, `MIDTRANS_CLIENT_KEY` | api | Hanya di backend; tidak pernah dikirim ke aplikasi atau panel (PRD 6.2) |

Alamat API untuk aplikasi diberikan saat *build* dengan `--dart-define=API_URL=...`. Bawaannya `http://10.0.2.2:8000`, yaitu alamat laptop dilihat dari emulator Android.

### 2.4 Waktu dan Uang

- **Zona waktu.** Semua kolom `DATETIME` berisi waktu WIB tanpa informasi zona. MySQL berjalan dengan `--default-time-zone=+07:00`, dan semua container memakai `TZ=Asia/Jakarta`, sehingga `NOW()` di MySQL, `datetime.now()` di Python, dan `now()` di Laravel menghasilkan waktu yang sama. Indonesia tidak memakai DST, jadi selisih tetap +07:00 aman.
- **Uang.** Semua nominal disimpan sebagai bilangan bulat rupiah (`INT`), tanpa pecahan (NFR-08). Format `Rp12.500` hanya dibuat di lapisan tampilan.

## 3. Rancangan Basis Data

### 3.1 Kepemilikan Skema

| Tabel | Pemilik skema | Dipetakan oleh |
| --- | --- | --- |
| `users`, `kategori`, `produk`, `pengaturan`, `transaksi`, `transaksi_item`, `pembayaran_midtrans`, `pergerakan_stok`, `model_versi`, `prediksi` | Revisi Alembic di `backend/alembic/versions/` | Model SQLAlchemy (`backend/app/models.py`) dan model Eloquent tanpa migrasi |
| `admins`, `admin_password_reset_tokens`, `sessions`, `cache`, `cache_locks`, `jobs`, `job_batches`, `failed_jobs` | Migrasi Laravel di `admin/database/migrations/` | Model Eloquent |

Perubahan skema tabel domain hanya lewat revisi Alembic (NFR-13). `alembic/env.py` menyaring tabel milik Laravel, sehingga `alembic check` dan *autogenerate* tidak mencoba menghapusnya. Revisi diberi nomor urut eksplisit:

| Revisi | Isi |
| --- | --- |
| `0001_akun_dan_data_master` | `users`, `kategori`, `produk`, `pengaturan` beserta baris pengaturan id 1 |
| `0002_transaksi_dan_stok` | `transaksi`, `transaksi_item`, `pembayaran_midtrans`, `pergerakan_stok` |
| `0003_prediksi` | `model_versi`, `prediksi` |
| `0004_login_terakhir_dan_peran_sistem` | Kolom `users.login_terakhir`; peran `sistem` untuk akun "Data Historis" transaksi impor |

Nama *constraint* mengikuti konvensi tetap (`pk_<tabel>`, `fk_<tabel>_<kolom>`, `uq_<tabel>_<kolom1>_<kolom2>`, `ck_<tabel>_<nama>`, `ix_<tabel>_<kolom>`), sehingga revisi berikutnya dapat menghapus atau mengubahnya dengan nama yang pasti.

### 3.2 ERD

```mermaid
erDiagram
    users ||--o{ transaksi : "mencatat (kasir_id)"
    kategori ||--o{ produk : "mengelompokkan"
    transaksi ||--|{ transaksi_item : "berisi"
    produk ||--o{ transaksi_item : "terjual di"
    transaksi ||--o| pembayaran_midtrans : "dibayar lewat"
    produk ||--o{ pergerakan_stok : "punya kartu stok"
    transaksi |o--o{ pergerakan_stok : "menjadi referensi"
    produk ||--o{ prediksi : "diprediksi"
    model_versi |o--o{ prediksi : "menghasilkan"

    users {
        int id PK
        varchar nama
        varchar email UK
        varchar password_hash "Argon2id"
        enum peran "kasir | pemilik | sistem"
        bool aktif
        datetime login_terakhir "nullable"
    }
    kategori {
        int id PK
        varchar nama UK
        int urutan
        bool aktif
    }
    produk {
        int id PK
        varchar nama UK
        int kategori_id FK
        int harga "rupiah, > 0"
        int umur_simpan_hari ">= 1"
        varchar foto "path, nullable"
        int stok ">= 0"
        bool aktif
    }
    pengaturan {
        int id PK "selalu 1"
        decimal faktor_pengaman "0..2"
        time jam_pelatihan
        json hari_tutup "nomor hari ISO"
    }
    transaksi {
        int id PK
        varchar nomor UK "juga order_id Midtrans"
        int kasir_id FK
        datetime waktu
        int total "> 0"
        enum metode "tunai | non_tunai"
        enum status
        int uang_diterima "nullable, tunai"
        enum sumber "aplikasi | impor"
        varchar kunci_idempoten UK "nullable"
        varchar alasan_batal "nullable"
        varchar dibatalkan_oleh "nullable"
        datetime dibatalkan_pada "nullable"
    }
    transaksi_item {
        int id PK
        int transaksi_id FK
        int produk_id FK
        int jumlah "> 0"
        int harga "harga saat transaksi"
        int subtotal
    }
    pembayaran_midtrans {
        int id PK
        int transaksi_id FK,UK
        varchar order_id UK
        varchar snap_token
        varchar redirect_url
        datetime kedaluwarsa_pada
        varchar midtrans_transaction_id "nullable"
        varchar jenis_pembayaran "nullable"
        varchar status_midtrans "nullable"
        datetime waktu_lunas "nullable"
        json notifikasi_terakhir "nullable"
    }
    pergerakan_stok {
        int id PK
        int produk_id FK
        datetime waktu
        enum jenis
        enum jenis_penyesuaian "nullable"
        int jumlah "+/-, bukan 0"
        int saldo ">= 0"
        int transaksi_id FK "nullable"
        varchar dicatat_oleh "nullable"
        varchar keterangan "nullable"
    }
    model_versi {
        int id PK
        enum status "antre | berjalan | selesai | gagal"
        bool aktif
        datetime mulai_latih
        datetime selesai_latih
        date data_mulai
        date data_sampai
        int jumlah_data
        json parameter
        json metrik
        varchar path_berkas
        varchar catatan
    }
    prediksi {
        int id PK
        int produk_id FK
        date tanggal
        double nilai
        enum metode "model | seasonal_naive | rata_rata_7"
        double simpangan_galat
        int model_versi_id FK "nullable"
        datetime dibuat_pada
    }
```

Tabel milik Laravel tidak punya relasi *foreign key* ke tabel domain. `admins` sengaja terpisah dari `users` (US-03 KP 1). Karena itu, kolom yang mencatat admin pelaku (`transaksi.dibatalkan_oleh`, `pergerakan_stok.dicatat_oleh`) menyimpan **nama** admin sebagai teks, bukan *foreign key*. Kartu stok tetap terbaca walau akun admin itu kemudian dihapus.

Kecuali `transaksi_item`, `pergerakan_stok`, `pengaturan`, dan `prediksi`, setiap tabel domain juga punya `created_at` dan `updated_at` (nama mengikuti konvensi Eloquent agar panel bisa memakai *timestamps* bawaannya). Kolom ini tidak digambar di ERD.

### 3.3 Kamus Data

Tipe yang tertulis adalah tipe MySQL hasil migrasi. `BOOL` disimpan sebagai `TINYINT(1)`. Nilai ENUM sama dengan nama anggotanya di Python dan PHP, sehingga terbaca apa adanya oleh kedua sisi.

**`users`**: akun aplikasi Android, dibuat admin dari panel (US-02).

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `nama` | VARCHAR(100) | wajib | |
| `email` | VARCHAR(150) | wajib, unik | Disimpan huruf kecil (panel dan API sama-sama menormalkan) |
| `password_hash` | VARCHAR(255) | wajib | Argon2id, ditulis panel (`password_hash` PHP), diverifikasi API (pwdlib) |
| `peran` | ENUM('kasir','pemilik','sistem') | wajib | `sistem` hanya untuk akun "Data Historis" pemilik transaksi impor; selalu nonaktif dan tidak bisa dipilih di panel |
| `aktif` | BOOL | bawaan 1 | Akun nonaktif tidak bisa login dan token lamanya ditolak |
| `login_terakhir` | DATETIME | boleh NULL | Diisi API saat login dengan password berhasil |

**`kategori`** (US-04)

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `nama` | VARCHAR(50) | wajib, unik | |
| `urutan` | INT | bawaan 0 | Urutan tampil di filter kategori aplikasi |
| `aktif` | BOOL | bawaan 1 | |

**`produk`** (US-05)

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `nama` | VARCHAR(100) | wajib, unik | |
| `kategori_id` | INT | FK `kategori.id` ON DELETE RESTRICT, indeks | Kategori yang masih dipakai tidak bisa dihapus |
| `harga` | INT | `harga > 0` | Harga jual saat ini |
| `umur_simpan_hari` | INT | `>= 1`, bawaan 1 | Menentukan stok layak jual pada rekomendasi (PRD 5.7) dan isi halaman Sisa akhir hari |
| `foto` | VARCHAR(255) | boleh NULL | Path relatif di penyimpanan bersama |
| `stok` | INT | `stok >= 0`, bawaan 0 | Selalu sama dengan saldo terakhir kartu stok (KS-3) |
| `aktif` | BOOL | bawaan 1 | Produk nonaktif tidak tampil di katalog dan tidak diprediksi |

**`pengaturan`** (US-25): selalu satu baris, `id = 1`, dibuat oleh revisi 0001.

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK, `id = 1` | |
| `faktor_pengaman` | DECIMAL(3,2) | `0..2`, bawaan 0,50 | *k* pada rumus rekomendasi |
| `jam_pelatihan` | TIME | bawaan 23:00 | Jadwal pelatihan harian worker |
| `hari_tutup` | JSON | bawaan `[]` | Nomor hari ISO (1 = Senin ... 7 = Minggu), mis. `[3]`. Hanya menentukan tanggal yang tidak diprediksi. Eksplorasi M2 tidak menemukan hari tutup sepanjang tahun (Rabu tutup hanya musim dingin), jadi nilainya tetap `[]` |
| `updated_at` | DATETIME | | |

**`transaksi`** (US-08 sampai US-14)

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `nomor` | VARCHAR(30) | wajib, unik | `TRX-YYYYMMDD-<id>` untuk transaksi aplikasi, `IMP-<ticket_number>` untuk impor; juga dipakai sebagai `order_id` Midtrans |
| `kasir_id` | INT | FK `users.id` ON DELETE RESTRICT | Akun yang punya transaksi tidak bisa dihapus (US-02 KP 4) |
| `waktu` | DATETIME | wajib, indeks | |
| `total` | INT | `total > 0` | Jumlah subtotal semua item |
| `metode` | ENUM('tunai','non_tunai') | wajib | |
| `status` | ENUM('menunggu_pembayaran','lunas','gagal','dibatalkan') | wajib | Diagram status di bagian 6.3 |
| `uang_diterima` | INT | boleh NULL | Hanya tunai; kembalian = `uang_diterima − total` (tidak disimpan) |
| `sumber` | ENUM('aplikasi','impor') | bawaan `aplikasi` | |
| `kunci_idempoten` | VARCHAR(64) | boleh NULL, unik | Header `Idempotency-Key` dari aplikasi (US-08 KP 5) |
| `alasan_batal`, `dibatalkan_oleh`, `dibatalkan_pada` | VARCHAR(255), VARCHAR(100), DATETIME | boleh NULL | Pembatalan dari panel (US-11) |

Indeks tambahan: `(kasir_id, waktu)` untuk riwayat kasir per tanggal (US-10), dan `(status, waktu)` untuk laporan dan data latih yang hanya mengambil transaksi `lunas`.

**`transaksi_item`**

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `transaksi_id` | INT | FK ON DELETE CASCADE | |
| `produk_id` | INT | FK ON DELETE RESTRICT, indeks | Produk yang pernah terjual tidak bisa dihapus (US-05 KP 4) |
| `jumlah` | INT | `jumlah > 0` | |
| `harga` | INT | wajib | Harga saat transaksi (US-05 KP 3) |
| `subtotal` | INT | wajib | `jumlah × harga` |

Pasangan `(transaksi_id, produk_id)` unik: produk yang sama dalam satu transaksi selalu digabung menjadi satu baris.

**`pembayaran_midtrans`** (US-12 sampai US-14): satu baris per transaksi non-tunai.

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `transaksi_id` | INT | FK ON DELETE CASCADE, unik | |
| `order_id` | VARCHAR(50) | unik | Sama dengan `transaksi.nomor` |
| `snap_token`, `redirect_url` | VARCHAR(255) | wajib | Disimpan agar aplikasi bisa membuka ulang halaman Snap yang sama |
| `kedaluwarsa_pada` | DATETIME | wajib | 15 menit setelah dibuat |
| `midtrans_transaction_id`, `jenis_pembayaran`, `status_midtrans`, `waktu_lunas` | VARCHAR/DATETIME | boleh NULL | Diisi dari notifikasi atau API status Midtrans |
| `notifikasi_terakhir` | JSON | boleh NULL | Isi notifikasi terakhir apa adanya, untuk penelusuran |

**`pergerakan_stok`** (US-15 sampai US-18): kartu stok, satu baris per perubahan stok.

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `produk_id` | INT | FK ON DELETE RESTRICT | |
| `waktu` | DATETIME | bawaan `NOW()` | |
| `jenis` | ENUM('produksi','penjualan','pengembalian','penyesuaian') | wajib | `penjualan` juga dipakai untuk penahanan stok pembayaran non-tunai |
| `jenis_penyesuaian` | ENUM('sisa','rusak','koreksi') | wajib bila dan hanya bila `jenis = 'penyesuaian'` | |
| `jumlah` | INT | `jumlah <> 0` | Positif menambah, negatif mengurangi |
| `saldo` | INT | `saldo >= 0` | Stok produk setelah pergerakan ini |
| `transaksi_id` | INT | FK, boleh NULL, indeks | Referensi untuk penjualan dan pengembalian |
| `dicatat_oleh` | VARCHAR(100) | boleh NULL | Nama admin untuk pencatatan dari panel |
| `keterangan` | VARCHAR(255) | boleh NULL | Alasan penyesuaian (wajib di form panel, US-16 KP 2) |

Indeks `(produk_id, waktu)` melayani kartu stok per produk per rentang tanggal.

**`model_versi`** (US-23, US-24): satu baris per pelatihan.

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `status` | ENUM('antre','berjalan','selesai','gagal') | bawaan `antre` | |
| `aktif` | BOOL | bawaan 0, indeks | Paling banyak satu baris aktif; dijaga worker dalam satu transaksi |
| `mulai_latih`, `selesai_latih` | DATETIME | boleh NULL | |
| `data_mulai`, `data_sampai`, `jumlah_data` | DATE, DATE, INT | boleh NULL | Rentang dan banyaknya data latih |
| `parameter` | JSON | boleh NULL | Hiperparameter LightGBM dan daftar fitur |
| `metrik` | JSON | boleh NULL | WAPE, MAE, bias model dan pembanding, keseluruhan dan per produk, plus hasil simulasi KS-2 |
| `path_berkas` | VARCHAR(255) | boleh NULL | Relatif terhadap `backend/artifacts/` |
| `catatan` | VARCHAR(500) | boleh NULL | Alasan gagal, atau alasan model tidak diaktifkan (US-24 KP 3) |

**`prediksi`** (US-20 sampai US-22): prediksi 7 hari ke depan.

| Kolom | Tipe | Aturan | Keterangan |
| --- | --- | --- | --- |
| `id` | INT | PK | |
| `produk_id` | INT | FK ON DELETE CASCADE | |
| `tanggal` | DATE | indeks | |
| `nilai` | DOUBLE | wajib | ŷ(i,t) |
| `metode` | ENUM('model','seasonal_naive','rata_rata_7') | wajib | Selain `model` ditampilkan berlabel "pembanding" (US-20 KP 3) |
| `simpangan_galat` | DOUBLE | wajib | σ(i) pada rumus rekomendasi |
| `model_versi_id` | INT | FK ON DELETE SET NULL, indeks | |
| `dibuat_pada` | DATETIME | bawaan `NOW()` | |

Pasangan `(produk_id, tanggal)` unik. Setiap perhitungan ulang menimpa baris lama (*upsert*), sehingga dashboard cukup membaca tabel ini tanpa menjalankan model.

### 3.4 Aturan Integritas

| Aturan | Cara dijaga |
| --- | --- |
| Stok tidak pernah negatif (NFR-07) | `CHECK (stok >= 0)` di `produk` dan `CHECK (saldo >= 0)` di `pergerakan_stok` sebagai pengaman terakhir; pemeriksaan utama dilakukan aplikasi server setelah mengunci baris produk (bagian 6.2) |
| Saldo kartu stok = stok produk (KS-3) | Setiap perubahan `produk.stok` disertai tepat satu baris `pergerakan_stok` dalam transaksi basis data yang sama. Impor data historis tidak mengubah stok, jadi tidak membuat pergerakan |
| Harga historis tidak berubah | `transaksi_item.harga` menyimpan harga saat transaksi |
| Data yang sudah dipakai tidak bisa dihapus | FK `RESTRICT` dari `transaksi` ke `users`, dari `transaksi_item` dan `pergerakan_stok` ke `produk`, dari `produk` ke `kategori`; panel hanya menawarkan "Nonaktifkan" |
| Transaksi tidak tercatat ganda | `kunci_idempoten` unik |
| Notifikasi Midtrans tidak mengubah stok dua kali | Perubahan status hanya dari `menunggu_pembayaran`; status akhir tidak berubah lagi (bagian 6.3) |
| Penyesuaian selalu punya jenisnya | `CHECK ((jenis = 'penyesuaian') = (jenis_penyesuaian IS NOT NULL))` |

## 4. Autentikasi dan Otorisasi

### 4.1 Dua Jenis Akun

| | Akun aplikasi | Akun panel |
| --- | --- | --- |
| Tabel | `users` (Alembic) | `admins` (Laravel) |
| Peran | `kasir`, `pemilik` (`sistem` tidak bisa login) | Satu peran: admin |
| Cara login | `POST /auth/login`, JWT | Form login Filament, sesi Laravel di tabel `sessions` |
| Dibuat oleh | Admin dari halaman Pengguna aplikasi | Akun pertama dari `.env`, berikutnya oleh admin |

Pemilik toko memakai akun aplikasi berperan `pemilik` untuk Android dan akun panel terpisah untuk web. Tidak ada login tunggal lintas tabel.

Hash password kedua tabel memakai Argon2id. Untuk `users`, panel memaksa *driver* `argon2id` saat menyimpan, sehingga hash berbentuk `$argon2id$v=19$m=65536,t=4,p=1$...`. pwdlib di FastAPI memverifikasinya tanpa konversi; uji `test_auth.py` memakai hash yang benar-benar dibuat PHP.

### 4.2 Token

| | Access token | Refresh token |
| --- | --- | --- |
| Algoritma | HS256 dengan `JWT_SECRET` | sama |
| Klaim | `sub` (id user), `jenis: "access"`, `iat`, `exp` | `sub`, `jenis: "refresh"`, `iat`, `exp` |
| Umur | 15 menit | 7 hari |
| Dipakai di | Header `Authorization: Bearer ...` | Hanya badan `POST /auth/refresh` |

Klaim `jenis` mencegah refresh token dipakai sebagai access token dan sebaliknya. Peran dan status aktif **tidak** dimasukkan ke token: dependency `get_current_user` membaca baris `users` pada setiap request. Akibatnya, penonaktifan akun dan perubahan peran berlaku pada request berikutnya, tanpa daftar token yang dicabut (US-02 KP 3). Biayanya satu `SELECT` berdasarkan *primary key* per request, yang dapat diabaikan pada skala satu toko.

Token bersifat *stateless* dan refresh token tidak dirotasi di server. Keterbatasan ini diterima: refresh token tersimpan di Android Keystore lewat `flutter_secure_storage`, dan akun yang bocor cukup dinonaktifkan admin.

### 4.3 Alur Login dan Pembaruan Token

```mermaid
sequenceDiagram
    autonumber
    participant V as LoginView / ViewModel
    participant R as AuthRepository
    participant C as ApiClient
    participant S as SesiStore
    participant A as FastAPI

    V->>R: masuk(email, password)
    R->>A: POST /auth/login (form)
    A-->>R: 200 {access_token, refresh_token}
    R->>A: GET /users/me (Bearer access)
    A-->>R: 200 {id, nama, email, peran}
    R->>S: simpan(token, pengguna)
    S-->>V: notifyListeners → PosApp menampilkan ShellView sesuai peran

    Note over C,A: Beberapa menit kemudian, access token kedaluwarsa
    C->>A: GET /... (access lama)
    A-->>C: 401
    C->>A: POST /auth/refresh {refresh_token}
    alt refresh diterima
        A-->>C: 200 pasangan token baru
        C->>S: perbaruiToken
        C->>A: ulangi request awal sekali
    else refresh ditolak (401/403)
        C->>S: hapus() → kembali ke Login
    end
```

Rincian perilaku `ApiClient`:

- Beberapa request yang mendapat 401 bersamaan berbagi **satu** panggilan refresh.
- Kegagalan jaringan atau galat 5xx saat refresh **tidak** menghapus sesi, supaya kasir tidak terlempar ke layar login hanya karena Wi-Fi putus sebentar.
- Balasan 403 berisi "Akun dinonaktifkan oleh admin" pada request mana pun langsung menghapus sesi.

### 4.4 Aturan Akses

| Kode | Kapan | Pesan (`detail`) |
| --- | --- | --- |
| 401 | Token tidak ada, rusak, kedaluwarsa, jenisnya salah, atau usernya sudah dihapus | "Token tidak valid atau sudah kedaluwarsa" |
| 401 | Login dengan email atau password salah | "Email atau password salah" (sama untuk keduanya) |
| 403 | Akun nonaktif atau berperan `sistem` | "Akun dinonaktifkan oleh admin" |
| 403 | Peran tidak diizinkan untuk endpoint itu | "Akses hanya untuk peran: pemilik" |

Saat login, status aktif baru diperiksa setelah password terbukti benar. Bila email tidak terdaftar, server tetap menjalankan satu verifikasi Argon2 terhadap hash pengganti, supaya waktu balasan tidak membocorkan email mana yang terdaftar.

Endpoint REST memakai alias dependency `UserAktif` (kasir atau pemilik) atau `UserPemilik` (khusus pemilik), dibuat dengan `butuh_peran(...)`. Resolver GraphQL memakai pemeriksaan yang sama lewat konteks Strawberry (pola `pertemuan10/backend/app/gql/konteks.py`). Endpoint `/internal/*` memeriksa header `X-Internal-Token` terhadap `INTERNAL_TOKEN` dengan perbandingan waktu-konstan.

## 5. Kontrak API

### 5.1 Konvensi Umum

- Basis URL pengembangan `http://<host>:8000`. Dokumentasi interaktif di `/docs` hanya aktif bila `APP_ENV` bukan `production` (NFR-06).
- Badan request dan balasan berupa JSON, kecuali login (form `application/x-www-form-urlencoded` sesuai OAuth2).
- Nama field memakai `snake_case` di REST dan `camelCase` di GraphQL (bawaan Strawberry).
- Waktu dikirim sebagai string ISO 8601 tanpa zona (`2026-12-14T07:30:00`), yang berarti WIB. Tanggal: `2026-12-14`. Uang: bilangan bulat rupiah.
- Galat mengikuti bentuk bawaan FastAPI: `{"detail": "pesan"}`. Galat validasi (422) berbentuk `{"detail": [{"loc": [...], "msg": "..."}]}`. Pesan sudah dalam Bahasa Indonesia dan boleh ditampilkan langsung ke pengguna.
- Galat dengan data tambahan memakai `detail` berupa objek yang selalu memuat `pesan`, misalnya stok kurang (bagian 5.2.3).

| Kode | Arti |
| --- | --- |
| 200 / 201 | Berhasil / data baru dibuat |
| 202 | Diterima untuk diproses di latar belakang (pelatihan model) |
| 400 | Permintaan melanggar aturan bisnis, mis. uang diterima kurang dari total |
| 401 / 403 | Lihat bagian 4.4 |
| 404 | Data tidak ada atau bukan milik pengguna (kasir membuka transaksi kasir lain) |
| 409 | Bentrok dengan keadaan data: stok tidak cukup, status pembayaran sudah final |
| 422 | Format request tidak valid |
| 503 | Basis data tidak bisa dihubungi (`/health`) |

### 5.2 REST

Daftar lengkap endpoint ada di PRD 8.1. Bagian ini merinci bentuk request dan balasan.

#### 5.2.1 Autentikasi (M1, sudah dibangun)

```http
POST /auth/login
Content-Type: application/x-www-form-urlencoded

username=rina@tokorotisenja.id&password=...
```

```json
{ "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "bearer" }
```

```http
POST /auth/refresh
Content-Type: application/json

{ "refresh_token": "eyJ..." }
```

Balasan sama dengan login.

```http
GET /users/me
Authorization: Bearer eyJ...
```

```json
{ "id": 2, "nama": "Rina Wulandari", "email": "rina@tokorotisenja.id", "peran": "kasir" }
```

`GET /health` membalas `{"status": "ok", "waktu_server": "2026-12-13T20:38:17", "database": "ok"}`, atau 503 bila basis data tidak terjangkau.

#### 5.2.2 Katalog dan Stok (M4, sudah dibangun)

`GET /kategori` membalas kategori aktif terurut `urutan`, lalu `nama`:

```json
[{ "id": 1, "nama": "Roti", "urutan": 1 }]
```

`GET /produk?q=crois&kategori_id=1` membalas produk aktif dari kategori aktif, terurut nama. `q` dicocokkan sebagai potongan nama tanpa membedakan huruf besar-kecil; `%` dan `_` diperlakukan sebagai huruf biasa:

```json
[{
  "id": 7, "nama": "Croissant", "kategori_id": 1, "harga": 15500,
  "stok": 12, "foto_url": "http://10.0.2.2:8000/media/produk/3f2a.webp"
}]
```

`foto_url` bernilai `null` bila produk tidak berfoto; aplikasi lalu menampilkan gambar pengganti. URL dibentuk dari host yang dipakai aplikasi (`request.url_for`), jadi tetap benar untuk emulator (`10.0.2.2`) maupun ponsel di jaringan lokal. Katalog sampai 300 produk dikirim sekaligus tanpa paginasi (NFR-02).

Aplikasi memuat seluruh katalog sekali, lalu mencari dan menyaring di perangkat, sehingga tidak ada request untuk setiap huruf yang diketik. Parameter `q` dan `kategori_id` tetap tersedia dan diuji. Chip kategori hanya ditampilkan untuk kategori yang punya produk di katalog. Di layar, produk yang masih berstok tampil lebih dulu dan produk habis di bawahnya, masing-masing tetap terurut nama; urutan ini hanya berubah saat katalog dimuat ulang, jadi kartu tidak berpindah selama kasir mengisi keranjang.

`GET /stok` (US-19) membalas produk yang sama dengan `GET /produk`, terurut stok terkecil lalu nama, dengan nama kategori untuk ditampilkan di layar Stok:

```json
[{ "id": 7, "nama": "Croissant", "kategori": "Pastri", "stok": 0 }]
```

#### 5.2.3 Transaksi (M4 sudah dibangun, M6)

```http
POST /transaksi
Authorization: Bearer eyJ...
Idempotency-Key: 5d1f0a8e-6c1b-4f43-9a7e-2c1f1b0f9a10

{
  "metode": "tunai",
  "uang_diterima": 50000,
  "item": [{ "produk_id": 7, "jumlah": 2 }, { "produk_id": 3, "jumlah": 1 }]
}
```

- Server tidak memercayai harga atau total dari aplikasi. Harga diambil dari `produk.harga` saat itu, lalu total dihitung ulang.
- `Idempotency-Key` wajib, 8–64 karakter huruf, angka, atau `-`. Aplikasi membuat UUID v4 sekali untuk satu isi keranjang, saat Selesaikan pertama kali ditekan, dan memakainya lagi untuk setiap kiriman ulang selama isi keranjang tidak berubah. Kunci baru dibuat bila isi keranjang berubah atau setelah transaksi berhasil.
- Bila kunci sudah tersimpan, server membalas **200** dengan struk transaksi yang sudah ada, tanpa memeriksa stok lagi dan tanpa membuat transaksi baru (UAT-05). Syaratnya, kasir dan daftar item sama dengan kiriman pertama. Kunci yang sama dengan kasir lain atau isi berbeda dibalas 422 "Kunci idempoten sudah dipakai untuk transaksi lain". Kunci dari kiriman yang ditolak (400 atau 409) tidak tersimpan, jadi boleh dipakai lagi.
- Item dengan `produk_id` sama digabung lebih dulu. `uang_diterima` wajib untuk tunai; kurang dari total dibalas 400 "Uang diterima kurang dari total belanja Rp…". Sampai M6, `"metode": "non_tunai"` dibalas 400 "Pembayaran non-tunai belum tersedia".
- Nomor transaksi `TRX-YYYYMMDD-<id>` dengan id minimal 4 digit (`TRX-20261214-0041`, atau `TRX-20261214-135714` untuk id besar). Nomor dibentuk dari id transaksi itu sendiri di dalam transaksi basis data yang sama (bagian 6.1), sehingga pasti unik tanpa tabel penghitung.
- Balasan 201 berisi struk lengkap, dengan bentuk yang sama dengan `GET /transaksi/{id}`:

```json
{
  "id": 1532, "nomor": "TRX-20261214-1532", "waktu": "2026-12-14T07:42:10",
  "kasir": { "id": 2, "nama": "Rina Wulandari" },
  "metode": "tunai", "status": "lunas",
  "item": [
    { "produk_id": 7, "nama": "Croissant", "jumlah": 2, "harga": 15500, "subtotal": 31000 },
    { "produk_id": 3, "nama": "Baguette", "jumlah": 1, "harga": 17000, "subtotal": 17000 }
  ],
  "total": 48000, "uang_diterima": 50000, "kembalian": 2000,
  "pembayaran": null
}
```

- Stok tidak cukup dibalas 409 dan tidak ada yang tersimpan (US-08 KP 4). Semua produk yang bermasalah disebut sekaligus, bukan hanya yang pertama. `stok` berarti jumlah yang masih bisa dijual; produk yang sudah dinonaktifkan atau kategorinya nonaktif ikut tercantum dengan `stok` 0 dan keterangan "tidak dijual lagi":

```json
{ "detail": {
  "pesan": "Stok tidak cukup: Croissant (tersisa 1), Banette (habis)",
  "produk": [
    { "produk_id": 7, "nama": "Croissant", "stok": 1, "diminta": 2 },
    { "produk_id": 4, "nama": "Banette", "stok": 0, "diminta": 1 }
  ]
} }
```

  Aplikasi menampilkan `pesan` di layar Pembayaran beserta tombol "Ubah keranjang". Isi keranjang tidak dikosongkan dan jumlahnya tidak diubah otomatis. Item yang tercantum ditandai ("Stok tersisa 1", "Stok habis", "Tidak dijual lagi") dan tombol Bayar dinonaktifkan sampai kasir mengurangi atau menghapusnya. Katalog dimuat ulang supaya stok yang tampil sudah terbaru.

- Untuk `"metode": "non_tunai"`, `uang_diterima` tidak dikirim. Balasan 201 berstatus `menunggu_pembayaran` dan `pembayaran` berisi `{ "redirect_url": "...", "kedaluwarsa_pada": "..." }` untuk dibuka di WebView.

| Endpoint | Balasan |
| --- | --- |
| `GET /transaksi?tanggal=2026-12-14&kasir_id=2` | Daftar ringkas `{id, nomor, waktu, kasir: {id, nama}, total, metode, status}`, terbaru dulu. Tanpa `tanggal` berarti hari ini. Kasir selalu dibatasi ke transaksinya sendiri; `kasir_id` hanya berlaku untuk pemilik |
| `GET /transaksi/{id}` | Struk seperti di atas; 404 "Transaksi tidak ditemukan" bila tidak ada atau kasir membuka transaksi kasir lain |
| `GET /transaksi/{id}/status` | `{"status": "...", "status_midtrans": "..."}`. Bila masih menunggu dan belum ada notifikasi, backend bertanya ke API status Midtrans lebih dulu (US-12 KP 3) |
| `POST /transaksi/{id}/batal-pembayaran` | Membatalkan di Midtrans, status menjadi `gagal`, stok kembali. 409 bila status sudah final |
| `POST /midtrans/notifikasi` | Selalu 200 untuk notifikasi valid (termasuk yang berulang); 403 untuk `signature_key` salah; 400 untuk nominal yang tidak cocok |
| `POST /internal/model/latih` | 202 `{"model_versi_id": 12, "status": "antre"}`; 409 bila sudah ada pelatihan yang antre atau berjalan |
| `GET /internal/rekomendasi?tanggal=2026-12-14` (M5) | Rekomendasi produksi per produk aktif untuk form Produksi panel (bagian 6.2); isi sama dengan *query* GraphQL `rekomendasiProduksi` |
| `GET /media/{path}` | Berkas foto produk dari penyimpanan bersama (bagian 2.2), tanpa autentikasi; 404 bila tidak ada. Dipakai lewat `foto_url` |

### 5.3 GraphQL (M5)

Satu endpoint `POST /graphql`, autentikasi JWT yang sama. Semua operasi berupa *query* (hanya baca). Kode skema mengikuti pola pertemuan 10: `app/gql/types.py`, `app/gql/schema.py`, `app/gql/konteks.py`. Rancangan skema:

```graphql
type Query {
  dashboard(tanggal: Date): Dashboard!                                    # pemilik
  laporanPenjualan(mulai: Date!, sampai: Date!, kelompok: Kelompok!): LaporanPenjualan!
  penjualanPerJam(mulai: Date!, sampai: Date!): [SelPerJam!]!
  prediksi(produkId: Int!, hari: Int = 7): GrafikPrediksi!
  rekomendasiProduksi(tanggal: Date!): [Rekomendasi!]!
  produkBerisikoHabis: [RisikoHabis!]!
  kartuStok(produkId: Int!, mulai: Date!, sampai: Date!): [PergerakanStok!]!
  modelAktif: ModelVersi
}

enum Kelompok { HARI MINGGU BULAN }

type Dashboard {
  omzet: Int!
  jumlahTransaksi: Int!
  rataRataTransaksi: Int!
  pembanding: RingkasanHari!        # hari yang sama minggu lalu
  omzet7Hari: [TitikOmzet!]!
  produkTerlaris(batas: Int = 5): [ProdukTerjual!]!
  berisikoHabis: [RisikoHabis!]!
  rekomendasiBesok: [Rekomendasi!]!
}

type Rekomendasi {
  produk: Produk!
  prediksi: Float!
  stokLayakJual: Int!
  faktorPengaman: Float!
  jumlah: Int!                      # R(i,t), PRD 5.7
  metode: MetodePrediksi!           # MODEL atau salah satu pembanding
}

type RisikoHabis { produk: Produk!  stok: Int!  sisaPermintaan: Float!  selisih: Float! }

type GrafikPrediksi {
  produk: Produk!
  aktual: [TitikUnit!]!             # 4 minggu terakhir
  prediksi: [TitikPrediksi!]!       # 7 hari ke depan
}
```

Dashboard aplikasi pemilik (US-28 KP 2) memanggil satu query `dashboard` yang hanya meminta field yang dibutuhkan layar P01. Galat GraphQL memakai `extensions.code` (`UNAUTHENTICATED`, `FORBIDDEN`, `BAD_USER_INPUT`), yang di aplikasi diterjemahkan ke kode HTTP setara agar penanganannya sama dengan REST.

Perhitungan yang dipakai REST dan GraphQL sekaligus (ringkasan penjualan, rekomendasi, risiko habis) ditaruh di `app/layanan/`, sehingga router dan resolver hanya menerjemahkan masukan dan keluaran.

## 6. Alur Proses Penting

### 6.1 Transaksi Tunai

```mermaid
sequenceDiagram
    autonumber
    participant K as Aplikasi (PembayaranViewModel)
    participant A as FastAPI (layanan/transaksi.py)
    participant D as MySQL

    K->>A: POST /transaksi + Idempotency-Key
    A->>D: COMMIT (akhiri bacaan akun kasir)
    A->>D: SELECT ... FROM produk WHERE id IN (...) ORDER BY id FOR UPDATE
    A->>D: cari transaksi dengan kunci ini
    alt kunci sudah ada
        A->>D: ROLLBACK
        A-->>K: 200 struk lama
    else kunci baru
        A->>A: cek aktif dan stok semua produk, hitung total dari harga DB
        alt ada yang kurang atau tidak dijual
            A->>D: ROLLBACK
            A-->>K: 409 semua produk yang bermasalah
        else cukup
            A->>D: INSERT transaksi (nomor sementara), lalu isi nomor TRX dari id
            A->>D: INSERT transaksi_item
            A->>D: UPDATE produk SET stok = saldo baru
            A->>D: INSERT pergerakan_stok (penjualan, saldo baru, transaksi_id)
            A->>D: COMMIT
            A-->>K: 201 struk
        end
    end
```

Logika ini ada di `app/layanan/transaksi.py` (`buat_tunai`); router hanya menerjemahkan galat ke kode HTTP. Pengurangan stok memakai `app/layanan/stok.py`, cermin `LayananStok` panel (bagian 6.2).

- Baris produk dikunci dengan `SELECT ... FOR UPDATE` **terurut id**. Dua kasir yang menjual produk sama akan antre di kunci baris, dan urutan yang tetap mencegah *deadlock* bila keranjang mereka berisi produk yang sama dalam urutan berbeda (UAT-04).
- **Kunci idempoten diperiksa setelah baris produk terkunci**, dengan `SELECT` biasa. MySQL memakai REPEATABLE READ: *snapshot* dibuat pada bacaan biasa pertama di dalam transaksi. Karena itu transaksi baca yang dibuka saat memeriksa akun kasir diakhiri dulu (`COMMIT`), sehingga *snapshot* baru terbentuk setelah kunci didapat dan transaksi kasir lain yang baru selesai sudah terlihat. Tanpa urutan ini, kiriman kembar yang menunggu kunci produk tidak akan melihat transaksi kiriman pertama, lalu salah membalas 409 "habis" untuk transaksi yang sebenarnya sudah lunas. Pemeriksaan kunci tidak memakai `FOR UPDATE`, karena kunci celah (*gap lock*) pada indeks unik yang belum berisi nilai itu bisa memicu *deadlock* antara dua kiriman kembar.
- Bila dua kiriman dengan kunci sama tetap lolos bersamaan (mis. keranjang berisi produk berbeda dari yang dikunci kiriman lain), salah satunya gagal pada `UNIQUE (kunci_idempoten)`. Server menangkap `IntegrityError`, membatalkan transaksinya, lalu membalas transaksi yang sudah tersimpan (UAT-05).
- *Deadlock* (MySQL 1213) atau batas waktu kunci (1205) diulang sampai 3 kali, sama seperti `DB::transaction(..., 3)` di panel.
- Nomor transaksi dibuat setelah `INSERT` di dalam transaksi yang sama: `TRX-` + tanggal + `id` minimal 4 digit. Baris disisipkan dulu dengan nomor sementara acak (`TMP-...`) karena kolom `nomor` wajib dan unik, lalu diganti sebelum `COMMIT`. Pecahan detik dibuang dari `waktu` supaya tanggal di nomor sama dengan tanggal yang tersimpan (DATETIME MySQL membulatkan pecahan detik).
- `transaksi.sumber` berisi `aplikasi` untuk transaksi dari endpoint ini, `impor` untuk data historis.

**Kiriman ulang dari aplikasi.** Aplikasi tidak bisa membedakan "server belum menerima" dari "server sudah menyimpan tetapi balasannya hilang" bila koneksi terputus atau waktu habis. Dalam keadaan itu layar Pembayaran tidak mengosongkan keranjang, menampilkan "Koneksi terputus sebelum server membalas, jadi transaksi mungkin sudah tersimpan", dan tombol berubah menjadi "Coba lagi". Kiriman ulang memakai kunci yang sama, sehingga server membalas struk yang sudah tersimpan (200) atau menyimpannya untuk pertama kali (201). Bila kasir malah mengubah keranjang, kunci baru dibuat dan transaksi sebelumnya (bila memang tersimpan) tetap ada; pesan di layar mengingatkan hal ini, dan kasir dapat memeriksanya di Riwayat.

### 6.2 Perubahan Stok dari Panel

Produksi (US-15), penyesuaian (US-16), sisa akhir hari (US-17), dan pembatalan transaksi (US-11) ditulis panel lewat satu kelas layanan, `app/Services/LayananStok.php`. Tidak ada kode panel lain yang mengubah `produk.stok`: kolom itu tidak *fillable* di model `Produk`, dan form produk tidak punya isian stok.

```mermaid
sequenceDiagram
    autonumber
    participant H as Halaman Filament
    participant L as LayananStok
    participant D as MySQL

    H->>L: catatProduksi / sesuaikan / catatSisaAkhirHari
    L->>L: bentuk PerubahanStok (cek jenis, tanda jumlah, alasan)
    L->>D: BEGIN
    L->>D: SELECT ... FROM produk WHERE id IN (...) ORDER BY id FOR UPDATE
    loop setiap perubahan
        alt stok + jumlah < 0
            L->>D: ROLLBACK
            L-->>H: StokTidakCukup (nama produk, stok terbaru)
        else cukup
            L->>D: UPDATE produk SET stok = saldo baru
            L->>D: INSERT pergerakan_stok (jenis, jumlah, saldo, dicatat_oleh, keterangan)
        end
    end
    L->>D: COMMIT
```

- **Satu pemanggilan, satu transaksi.** Semua baris dari satu kali simpan (mis. 8 produk di form Produksi) tercatat bersama atau tidak sama sekali. `DB::transaction()` diulang sampai 3 kali bila terjadi *deadlock*.
- **Kunci terurut id**, sama dengan API (bagian 6.1), sehingga panel dan kasir yang mengubah beberapa produk yang sama tidak saling mengunci melingkar.
- **Aturan sebelum basis data.** Objek `PerubahanStok` menolak jumlah 0, produksi atau pengembalian bernilai negatif, sisa atau rusak bernilai positif, penyesuaian tanpa jenis atau tanpa alasan. Hanya koreksi yang boleh menambah atau mengurangi.
- **Stok tidak negatif** diperiksa setelah baris dikunci, jadi angka di pesan `StokTidakCukup` adalah stok terbaru. Form juga membatasi jumlah dengan stok yang terlihat, tetapi pemeriksaan di layanan inilah yang menentukan, karena stok bisa berubah oleh penjualan setelah form dibuka. `CHECK (stok >= 0)` di MySQL tetap menjadi pengaman terakhir.
- **Waktu selalu saat disimpan.** Tanggal produksi tidak bisa dipilih mundur. Kartu stok diurutkan menurut `id`, karena saldo setiap baris dihitung saat baris produk terkunci; urutan `id` per produk adalah urutan saldo yang sebenarnya, dan `waktu` hanya ditampilkan.
- **Sisa akhir hari** mengisi jumlah sisa sama dengan stok produk berumur simpan 1 hari yang masih berstok. Produk dengan sisa 0 dilewati. Sisa dicatat sebagai penyesuaian `sisa` dengan keterangan "Sisa akhir hari".
- **Kartu stok** menampilkan saldo awal (saldo baris terakhir sebelum rentang), masuk, keluar, dan saldo akhir. Bila rentang mencakup hari ini dan saldo akhir berbeda dengan `produk.stok`, halaman menampilkan peringatan, sehingga pelanggaran KS-3 langsung terlihat.
- **Pembatalan transaksi** (US-11, M7) memakai layanan yang sama dengan pergerakan `pengembalian` dan `transaksi_id`.

**Aturan stok yang sama di Python dan PHP.** Penjualan ditulis FastAPI, sedangkan produksi, penyesuaian, dan sisa ditulis panel. Agar aturannya tidak bercabang, `backend/app/layanan/stok.py` mencerminkan `LayananStok` (objek `PerubahanStok` dengan aturan jenis dan tanda yang sama, `kunci_produk` terurut id, `terapkan` yang menghitung saldo dan menulis kartu stok). Bedanya, versi Python tidak melakukan `COMMIT` sendiri, karena pemanggilnya menyimpan transaksi, item, dan stok dalam satu transaksi basis data, dan versi Python mengumpulkan semua kekurangan sekaligus untuk balasan 409, sementara PHP berhenti di kekurangan pertama. Kesamaan keduanya dijaga oleh berkas skenario bersama `admin/tests/Fixtures/skenario-stok.json` (stok awal, daftar perubahan, dan hasil yang diharapkan: stok dan saldo akhir, `stok_tidak_cukup` beserta produk dan angkanya, atau `tidak_valid`). Berkas yang sama dijalankan oleh `admin/tests/Feature/SkenarioStokTest.php` dan `backend/tests/test_stok.py`; aturan yang diubah hanya di satu sisi membuat salah satu tes gagal.

**Isi dari rekomendasi** (US-15 KP 2) ditunda ke M5. Rumus rekomendasi (PRD 5.7) dipakai di dashboard aplikasi, GraphQL, halaman Prediksi panel, dan form Produksi, dan UAT-14 mensyaratkan angkanya sama di aplikasi dan panel. Karena itu rumusnya hanya ditulis sekali di `backend/app/layanan/rekomendasi.py`, dan panel mengambil hasilnya lewat `GET /internal/rekomendasi?tanggal=...` dengan `INTERNAL_TOKEN`, sama seperti `POST /internal/model/latih`. Kolom Rekomendasi dan tombolnya ditambahkan ke form Produksi bersama endpoint itu.

### 6.3 Status Transaksi Non-Tunai

```mermaid
stateDiagram-v2
    [*] --> menunggu_pembayaran: POST /transaksi non-tunai, stok ditahan
    [*] --> lunas: POST /transaksi tunai
    menunggu_pembayaran --> lunas: settlement / capture+accept
    menunggu_pembayaran --> gagal: expire, cancel, deny, failure, atau dibatalkan kasir; stok dikembalikan
    lunas --> dibatalkan: pembatalan panel (tunai, hari yang sama); stok dikembalikan
    gagal --> [*]
    dibatalkan --> [*]
```

- Perubahan status dijalankan dengan `UPDATE transaksi SET status = :baru WHERE id = :id AND status = 'menunggu_pembayaran'`. Bila tidak ada baris yang berubah, notifikasi itu dianggap ulangan dan tidak menyentuh stok (US-14 KP 2 dan KP 3).
- Penahanan stok dicatat sebagai pergerakan `penjualan` saat transaksi dibuat; pembayaran gagal menambah pergerakan `pengembalian` dengan referensi transaksi yang sama. Dengan begitu kartu stok tetap menjelaskan setiap perubahan.
- Notifikasi diverifikasi dengan `signature_key = SHA512(order_id + status_code + gross_amount + server_key)`, lalu `gross_amount` dicocokkan dengan `transaksi.total`.
- Worker memeriksa transaksi yang masih menunggu lebih dari 20 menit ke API status Midtrans (US-14 KP 4).

### 6.4 Pelatihan Model

1. Panel memanggil `POST /internal/model/latih`, atau worker sendiri pada `pengaturan.jam_pelatihan`. Keduanya membuat baris `model_versi` berstatus `antre`.
2. Worker memeriksa baris `antre` setiap beberapa detik, mengubahnya menjadi `berjalan`, lalu mengambil transaksi `lunas` sebagai data latih. Hari tanpa transaksi dianggap tutup dan tidak dipakai (PRD 5.1). Hari tutup mingguan di pengaturan hanya mengecualikan tanggal yang diprediksi; data historis pada hari itu tetap dipakai bila memang ada transaksinya.
3. Worker melatih LightGBM, menghitung metrik model dan pembanding pada periode uji, menyimpan berkas joblib, lalu mengisi `metrik`, `parameter`, dan `path_berkas`.
4. Bila WAPE model tidak lebih buruk dari pembanding terbaik, dalam satu transaksi basis data versi lama dinonaktifkan dan versi baru diaktifkan. Bila lebih buruk, versi lama tetap aktif dan alasannya ditulis di `catatan` (US-24 KP 3).
5. Prediksi 7 hari untuk semua produk aktif dihitung ulang dan di-*upsert* ke `prediksi`. Produk yang tidak memenuhi syarat model memakai metode pembanding (PRD 5.2).
6. Panel menampilkan status dengan membaca ulang `model_versi` secara berkala (*polling* Livewire).

**Transaksi uji tidak boleh masuk data latih.** Di basis data pengembangan ada transaksi buatan pengujian: `UJI-20261213230109` (M3) dan transaksi uji M4 yang dicatat di laporan `docs/pengujian/m4/`. Saat worker dibuat di M5, pengambilan data latih (`app/ml/data.py`) ditambah tiga saringan, dan jumlah baris yang tersaring dicatat di `model_versi.catatan`:

1. `nomor` berawalan `UJI-`;
2. transaksi milik akun uji (email berawalan `kasir-uji-` atau `pemilik-uji-`, yang sudah dinonaktifkan);
3. transaksi `sumber = 'aplikasi'` sebelum tanggal mulai pemakaian nyata, diatur lewat variabel lingkungan `DATA_LATIH_APLIKASI_MULAI` (kosong berarti semua transaksi aplikasi dipakai). Saringan ini menangkap transaksi uji manual yang tidak memakai akun uji.

Kode ML belum diubah di M4.

Kode ML ada di `backend/app/ml/` dan dipakai oleh *notebook* eksplorasi (M2) maupun worker (M5), supaya fitur dan cara evaluasi di laporan sama persis dengan yang berjalan di sistem.

| Modul | Isi |
| --- | --- |
| `data.py` | Penjualan harian per produk dari transaksi `lunas`, info produk, hari tutup dari pengaturan |
| `deret.py` | Deret harian lebar (indeks tanggal kalender lengkap, satu kolom per produk). Hari buka tanpa penjualan bernilai 0 sejak produk pertama terjual; hari tutup bernilai NaN. Aturan produk memenuhi syarat (PRD 5.2) dan tanggal yang diprediksi |
| `pembanding.py` | *Seasonal naive* (cadangan 14/21/28 hari lalu bila 7 hari lalu tutup, lalu rata-rata 7 hari) dan rata-rata 7 hari buka terakhir |
| `fitur.py` | Fitur PRD 5.5; statistik bergerak dihitung atas indeks kalender sampai *t*−7 sehingga hari tutup tidak dihitung 0 |
| `model.py` | `LGBMRegressor`; pemilihan 6 kandidat (Poisson, Tweedie 1,2/1,5 × 15/31 daun) dengan *early stopping* pada 28 hari validasi; simpan/muat joblib |
| `evaluasi.py` | Rolling origin dengan pelatihan ulang setiap asal, WAPE/MAE/bias, kriteria KS-1 |
| `simulasi.py` | Rumus rekomendasi PRD 5.7, simulasi sisa/kurang KS-2. Pada simulasi, σ dihitung berjalan dari galat 28 hari sebelum *t* (h = 1) agar tidak memakai galat hari *t* atau sesudahnya |
| `pipeline.py` | `evaluasi()` menjalankan PRD 5.3 lengkap dan `ke_json()` untuk `model_versi.metrik`; `prediksi_ke_depan()` melatih model final dengan seluruh data lalu memprediksi 7 hari |

Produk yang tidak memenuhi syarat memakai pembanding dengan WAPE validasi terkecil. Hasil evaluasi M2 ada di [pengujian/m2](pengujian/m2/README.md).

## 7. Struktur Backend dan Panel

### 7.1 Backend (FastAPI)

```text
backend/
├── alembic/versions/       # revisi skema bernomor 0001, 0002, ...
├── app/
│   ├── main.py             # membuat FastAPI, CORS, mendaftarkan router dan /graphql
│   ├── config.py           # Settings dari environment variable
│   ├── database.py         # engine, SessionLocal, Base + konvensi nama constraint
│   ├── models.py           # model SQLAlchemy (bagian 3)
│   ├── schemas.py          # skema Pydantic request/balasan REST
│   ├── security.py         # hash Argon2, buat/baca JWT
│   ├── deps.py             # get_db, get_current_user, butuh_peran, alias Annotated
│   ├── routers/            # satu berkas per kelompok endpoint: auth, health, media, katalog (kategori, produk, stok), transaksi; nanti midtrans, internal
│   ├── layanan/            # logika bisnis dipakai router dan GraphQL: katalog, stok, transaksi (M4); nanti midtrans, ringkasan, rekomendasi
│   ├── gql/                # Strawberry: konteks, types, schema
│   ├── ml/                 # fitur, model, evaluasi, rekomendasi
│   └── worker.py           # proses worker (M5)
├── scripts/impor_dataset.py  # impor data historis (M2, US-30); hanya pustaka standar + SQLAlchemy
├── notebooks/              # notebook eksplorasi dan perbandingan model (M2), dijalankan di laptop
├── tests/                  # pytest; SQLite in-memory untuk logika umum, MySQL untuk uji penguncian
├── artifacts/              # berkas model joblib (tidak di-commit)
├── requirements.txt        # API
├── requirements-ml.txt     # + pandas, NumPy, scikit-learn, LightGBM, joblib (worker, tes, notebook)
├── requirements-dev.txt    # + pytest (image pengembangan)
├── requirements-notebook.txt  # + JupyterLab, matplotlib (laptop saja)
├── Dockerfile, start.sh
```

Router tidak berisi logika bisnis selain validasi akses. Fungsi di `layanan/` menerima `Session` dan nilai biasa, lalu mengembalikan model atau objek hasil, sehingga mudah diuji tanpa HTTP.

**Varian image.** Satu `Dockerfile` dipakai untuk semua layanan Python. Argumen `INSTALL_DEV=true` (bawaan, compose pengembangan) memasang semua paket termasuk ML dan pytest. Untuk produksi (M7), `api` dibangun dengan `INSTALL_DEV=false`, sehingga hanya berisi `requirements.txt`. `worker` dibangun dengan `INSTALL_DEV=false INSTALL_ML=true`, yang juga memasang `libgomp1` yang dibutuhkan LightGBM. Paket ML (sekitar 225 MB) tidak ikut ke image API, karena API tidak menjalankan model: prediksi dibaca dari tabel `prediksi`.

**Impor data historis** (`python -m scripts.impor_dataset [csv] [--tanggal-impor YYYY-MM-DD]`, US-30). Rincian yang tidak tertulis di PRD 7:

- Nama produk tanpa huruf atau angka sama sekali (di dataset: `.`) dihitung sebagai nama kosong.
- Bila produk yang sama muncul beberapa kali dalam satu tiket dengan harga berbeda, item digabung dengan harga rata-rata tertimbang yang dibulatkan ke rupiah, sehingga `subtotal = jumlah × harga` tetap berlaku.
- Produk dicari berdasarkan nama, dan hanya produk yang dipakai transaksi baru yang dibuat. Produk yang sudah diganti namanya oleh admin tidak muncul lagi saat impor diulang.
- Akun "Data Historis" memakai email `data-historis@tokorotisenja.id`, peran `sistem`, nonaktif, dengan hash Argon2 dari kata acak yang langsung dibuang. Kategori "Belum dikategorikan" dibuat dengan `urutan` 999.
- Seluruh impor berjalan dalam satu transaksi basis data dan memasukkan data per 2.000 tiket. Impor penuh (135.685 transaksi) selesai dalam sekitar 13 detik.

### 7.2 Panel (Laravel + Filament)

```text
admin/
├── app/
│   ├── Enums/                    # Peran, JenisPergerakan, JenisPenyesuaian, ... (cermin ENUM MySQL)
│   ├── Models/                   # Admin, Pengguna (tabel users), Kategori, Produk, PergerakanStok, Transaksi, TransaksiItem, ...
│   ├── Services/                 # LayananStok (satu-satunya penulis stok di panel, bagian 6.2), PerubahanStok
│   ├── Exceptions/               # StokTidakCukup
│   ├── Support/Rupiah.php        # format Rp12.500 untuk tampilan
│   ├── Filament/
│   │   ├── Resources/            # Pengguna, Kategori, Produk, Penyesuaian stok (M3); Transaksi, Model (M5, M7)
│   │   ├── Pages/                # Produksi, Sisa akhir hari, Kartu stok (M3); Laporan, Pengaturan (M5, M7)
│   │   └── Widgets/              # kartu statistik dan grafik dashboard
│   └── Providers/Filament/AdminPanelProvider.php
├── database/migrations/          # hanya tabel internal Laravel
├── database/seeders/             # admin pertama (setiap start), KategoriContohSeeder (sekali, manual)
├── docker/start.sh, Dockerfile
└── tests/Feature/                # feature test Filament terhadap MySQL compose
```

Model Eloquent untuk tabel domain menyebut nama tabelnya secara eksplisit (mis. `Pengguna` → `users`) dan tidak punya migrasi.

**Data master dan stok (M3).** Penyesuaian stok dibuat sebagai *resource* atas `pergerakan_stok` (hanya baris berjenis `penyesuaian`, tanpa ubah dan hapus), sedangkan Produksi, Sisa akhir hari, dan Kartu stok adalah halaman kustom. Kategori dan produk yang sudah dipakai tidak menawarkan tombol Hapus, hanya status aktif. Produk dianggap sudah dipakai bila pernah terjual atau punya kartu stok. Kategori baru ditaruh di urutan terakhir sebelum "Belum dikategorikan" (urutan 999), dan urutan diubah dengan menyeret baris.

**Kategori produk impor.** Produk hasil impor masuk ke "Belum dikategorikan". `KategoriContohSeeder` (dijalankan sekali: `php artisan db:seed --class=KategoriContohSeeder`) membuat enam kategori contoh Toko Roti Senja dan memindahkan produk impor berdasarkan daftar nama dataset yang ditulis eksplisit. Umur simpan Minuman diatur 30 hari dan Kue kering dan permen 5 hari agar tidak masuk daftar Sisa akhir hari. Seeder hanya memindahkan produk yang masih di "Belum dikategorikan", sehingga pilihan admin tidak tertimpa. Produk yang tidak dikenali dipindahkan admin dengan aksi massal **Ubah kategori** di tabel produk. Feature test berjalan terhadap MySQL compose di dalam `DatabaseTransactions`, sehingga skema yang diuji sama dengan hasil Alembic dan data uji tidak tertinggal.

## 8. Struktur MVVM Aplikasi Android

### 8.1 Lapisan

```mermaid
flowchart TB
    subgraph UI["ui/ (per fitur)"]
        V["View<br/>widget: menampilkan state,<br/>meneruskan aksi"]
        VM["ViewModel<br/>ChangeNotifier: state layar,<br/>logika presentasi"]
    end
    subgraph DATA["data/"]
        RP["Repository<br/>satu pintu ke data,<br/>mengubah JSON jadi model"]
        SV["Service<br/>panggilan REST / GraphQL mentah"]
        MD["Model<br/>kelas data immutable"]
    end
    subgraph CORE["core/"]
        CF["config, theme, utils"]
    end
    API[("FastAPI")]

    V -- "watch / panggil metode" --> VM
    VM -- "memanggil" --> RP
    RP --> SV
    SV -- "HTTP" --> API
    RP -. "menghasilkan" .-> MD
    VM -. "memegang" .-> MD
```

| Lapisan | Boleh | Tidak boleh |
| --- | --- | --- |
| **View** | `context.watch<VM>()` untuk membaca state, memanggil metode VM, navigasi, menampilkan *snackbar* dan dialog, mengelola `TextEditingController` dan `Form` | Memanggil Repository atau Service; menyimpan state bisnis |
| **ViewModel** | Memegang state layar (`sedangMemuat`, `galat`, data), memanggil Repository, mengubah galat menjadi pesan | Mengimpor `package:flutter/material.dart` (cukup `foundation.dart`); memegang `BuildContext` |
| **Repository** | Menggabungkan Service, mengubah JSON menjadi model, menyimpan *cache* ringan bila perlu, memberi tahu perubahan global (mis. sesi) | Mengetahui widget atau layar |
| **Service** | Menyusun URL, header, badan request; memeriksa kode status lalu melempar `ApiException` | Menyimpan state |

Aturan ini memenuhi NFR-12: View hanya menampilkan state, ViewModel memegang logika layar, dan Repository menjadi satu-satunya pintu ke REST dan GraphQL.

### 8.2 Struktur Folder

Yang sudah dibangun (M1 dan M4) ditandai ✓; sisanya rancangan per tahap.

```text
mobile/lib/
├── main.dart                         ✓ menyusun Service → Repository, lalu MultiProvider
├── app.dart                          ✓ MaterialApp berlokal `id`; Login atau Shell sesuai sesi
├── core/
│   ├── config/api_config.dart        ✓ API_URL, batas waktu request
│   ├── theme/app_colors.dart         ✓ warna panduan gaya
│   ├── theme/app_theme.dart          ✓ ThemeData Material 3
│   └── utils/                        ✓ validasi.dart; format.dart (Rupiah, tanggal, jam WIB); uuid.dart (UUID v4 kunci idempoten)
├── data/
│   ├── models/                       ✓ pengguna, produk (Kategori, Produk, StokProduk), transaksi (Struk, TransaksiRingkas, ProdukKurang)   (+ dashboard, prediksi)
│   ├── services/
│   │   ├── api_client.dart           ✓ http + bearer + refresh otomatis
│   │   ├── api_exception.dart        ✓ membaca `detail` FastAPI (teks atau objek `pesan`); StokKurangException untuk 409
│   │   ├── token_storage.dart        ✓ flutter_secure_storage
│   │   ├── sesi_store.dart           ✓ token + profil, ChangeNotifier
│   │   ├── auth_service.dart         ✓
│   │   ├── produk_service.dart       ✓ /kategori, /produk, /stok
│   │   ├── transaksi_service.dart    ✓ POST /transaksi dengan Idempotency-Key, riwayat, struk
│   │   ├── graphql_client.dart         M5, pola pertemuan 10
│   │   └── dashboard_gql.dart, prediksi_gql.dart
│   └── repositories/
│       ├── auth_repository.dart      ✓
│       ├── produk_repository.dart    ✓ katalog (kategori + produk sekaligus), stok
│       ├── transaksi_repository.dart ✓ ChangeNotifier: memberi tahu setelah transaksi tersimpan atau 409
│       └── dashboard_repository.dart, prediksi_repository.dart
└── ui/
    ├── widgets/                      ✓ banner_galat, isian_berlabel, halaman_segera, gambar_produk, chip_status, keadaan_layar, kolom_cari
    ├── login/{view,viewmodel}/       ✓ M01
    ├── shell/view/                   ✓ navigasi bawah per peran, keranjang sesi, navigator bersarang tab Dashboard
    ├── profil/{view,viewmodel}/      ✓ M10
    ├── kasir/{view,viewmodel}/       ✓ M02–M03: KatalogViewModel, KeranjangViewModel, lembar keranjang
    ├── pembayaran/{view,viewmodel}/  ✓ M04 tunai   (+ non-tunai WebView M05–M06 di M6)
    ├── struk/{view,viewmodel}/       ✓ M07, dari pembayaran atau dari riwayat
    ├── riwayat/{view,viewmodel}/     ✓ M08 / P05, filter tanggal dan kasir (pemilik)
    ├── stok/{view,viewmodel}/        ✓ M09 / P06   (+ tanda berisiko habis untuk pemilik di M5)
    ├── dashboard/view/               ✓ dashboard_sementara_view: pintu ke Riwayat sampai P01 dibangun di M5
    └── prediksi/{view,viewmodel}/      M5 (P02–P03)
```

### 8.3 Injeksi Dependensi dan Siklus Hidup

- `main.dart` membuat objek berumur panjang sekali: `SesiStore`, `ApiClient`, Service, dan Repository. Objek ini dibagikan lewat `MultiProvider`.
- Setiap View membuat ViewModel-nya sendiri dengan `ChangeNotifierProvider(create: (ctx) => XViewModel(ctx.read<XRepository>()))`. ViewModel ikut dibuang saat layar ditutup.
- **Pengecualian: keranjang.** Isi keranjang tidak boleh hilang saat kasir berpindah tab (US-07 KP 6) dan harus tetap ada setelah pembayaran gagal (US-13 KP 3). Karena itu `KeranjangViewModel` dibuat di `ShellView`, di atas `IndexedStack`, sehingga hidup selama sesi login. Saat akun berganti, `ShellView` dibuat ulang (memakai `ValueKey(id pengguna)`) dan keranjang ikut kosong.
- **Perubahan data antarlayar lewat Repository.** `TransaksiRepository` adalah `ChangeNotifier` yang memberi tahu pendengarnya setelah transaksi tersimpan atau ditolak karena stok (409). `KatalogViewModel`, `StokViewModel`, dan `RiwayatViewModel` (bila tanggal terpilih hari ini) mendengarkannya lalu memuat ulang, jadi stok di katalog dan layar Stok langsung terbaru tanpa ViewModel saling mengenal. Setelah katalog dimuat, `KatalogViewModel` memanggil `KeranjangViewModel.sinkronkan` agar harga dan stok di keranjang ikut terbaru dan item yang tidak dijual lagi ditandai.
- **Kunci idempoten dipegang keranjang.** `KeranjangViewModel.kunciIdempoten` dibuat saat pertama diminta dan dibuang setiap kali isi keranjang (produk atau jumlah) berubah, tidak saat harga atau stok disinkronkan. `PembayaranViewModel` memakainya untuk setiap kiriman, sehingga "Coba lagi" setelah koneksi terputus tidak membuat transaksi ganda (bagian 6.1).
- **Riwayat pemilik dari Dashboard.** Navigasi bawah pemilik tidak punya tab Riwayat (PRD 9.1). Tab Dashboard punya `Navigator` sendiri (dibungkus `NavigatorPopHandler` agar tombol kembali Android menutup halaman di dalamnya lebih dulu), sehingga `RiwayatView` dan struk yang dibuka dari sana tetap menampilkan navigasi bawah seperti wireframe P05. Sampai M5, isi tab ini `DashboardSementaraView` yang berisi kartu "Riwayat transaksi".
- Peran menentukan layar awal tanpa logika navigasi di ViewModel: `PosApp` mendengarkan `AuthRepository`. Saat `pengguna` berubah dari `null` ke terisi, layar berganti ke `ShellView` sesuai peran; saat sesi dihapus (keluar, refresh ditolak, akun dinonaktifkan), layar kembali ke `LoginView`.

### 8.4 Pola State Layar

Setiap ViewModel yang memuat data memakai tiga keadaan yang sama, sesuai US-28 KP 3:

| Keadaan | Tampilan |
| --- | --- |
| Memuat (`sedangMemuat`, belum ada data) | Indikator progres atau *skeleton* |
| Galat (`galat != null`) | Pesan dari `pesanGalat(e)` dan tombol **Coba lagi** |
| Data | Isi layar; *pull-to-refresh* memanggil metode `muat()` yang sama |

Aksi yang mengubah data (Masuk, Selesaikan, Batalkan pembayaran) mengabaikan panggilan kedua selama request pertama masih berjalan, sehingga tombol tidak terkirim dua kali. Polanya mengikuti `LoginViewModel.masuk`.

### 8.5 Contoh Alur: Login

1. `LoginView` memvalidasi form lalu memanggil `LoginViewModel.masuk(email, password)`.
2. ViewModel menyalakan `sedangMemuat`, lalu memanggil `AuthRepository.masuk`.
3. Repository memanggil `AuthService.login` dan `AuthService.profil`, lalu menyimpan token dan profil ke `SesiStore`.
4. `SesiStore` memberi tahu pendengarnya; `PosApp` mengganti layar menjadi `ShellView`. ViewModel tidak melakukan navigasi sendiri.
5. Bila gagal, `ApiException` dari Service diubah menjadi pesan oleh `pesanGalat`, disimpan di `galat`, lalu ditampilkan View di `BannerGalat`.

## 9. Strategi Pengujian

| Bagian | Alat | Cakupan | Tahap |
| --- | --- | --- | --- |
| API | pytest + `TestClient`, SQLite in-memory | Auth, peran, kesehatan; layanan transaksi dan stok; verifikasi notifikasi Midtrans; fungsi ML | Semua tahap |
| API, penguncian | pytest terhadap MySQL compose | Dua transaksi bersamaan pada unit terakhir (UAT-04), idempotensi (UAT-05). SQLite tidak punya `FOR UPDATE`, jadi uji ini wajib memakai MySQL | M4 |
| Skema | `alembic check` dan *round-trip* `upgrade`/`downgrade` di MySQL | Model dan revisi selalu sama | Setiap revisi baru |
| Panel | PHPUnit + Livewire testing, MySQL compose dalam `DatabaseTransactions` | Login panel, resource dan halaman utama, layanan stok | M1, M3, M5 |
| Aplikasi | `flutter test` dengan `MockClient` (`ServerPalsu`) | ApiClient (refresh, galat), Repository, ViewModel, widget utama | Semua tahap |
| Manual | Emulator Android dan ponsel, Chrome | Skenario UAT PRD bagian 12, didokumentasikan dengan tangkapan layar di `docs/pengujian/` | Akhir setiap tahap |

Uji penguncian (`backend/tests/test_penguncian_mysql.py`, penanda `mysql`) memakai basis data terpisah `pos_uji` di server MySQL compose yang dibuat ulang dengan `alembic upgrade head`, sehingga data di `pos` tidak tersentuh. Akses root dibaca dari `MYSQL_ROOT_PASSWORD` (environment atau `project/.env`); bila MySQL tidak terjangkau, tes dilewati. Agar dua penjualan benar-benar bersamaan, koneksi ketiga mengunci baris produk lebih dulu, lalu tes menunggu sampai semua thread tercatat menunggu kunci di `performance_schema.data_lock_waits` sebelum kunci dilepas. (`information_schema.innodb_trx` tidak dipakai, karena isinya di-*cache* dan tidak diperbarui bila dibaca terus-menerus.)

Aturan stok yang sama di Python dan PHP diuji dengan berkas skenario bersama `admin/tests/Fixtures/skenario-stok.json` (bagian 6.2).

Hasil pengujian tahap M1 ada di [pengujian/m1](pengujian/m1/README.md), tahap M2 (impor, evaluasi model, KS-1, KS-2) di [pengujian/m2](pengujian/m2/README.md), tahap M3 (data master, stok, KS-3, UAT-03) di [pengujian/m3](pengujian/m3/README.md), dan tahap M4 (kasir, UAT-02 sisi aplikasi, UAT-03 lewat aplikasi, UAT-04, UAT-05) di [pengujian/m4](pengujian/m4/README.md).
