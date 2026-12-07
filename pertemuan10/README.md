# Pertemuan 10 — Autentikasi JWT dan Data per Pengguna

> Modul: [docs/modul-praktikum-flutter-pertemuan-10.md](docs/modul-praktikum-flutter-pertemuan-10.md)
>
> Latihan mandiri dan tugas (refresh token, auto-refresh, auto-logout): [docs/tugas-pertemuan-10.md](docs/tugas-pertemuan-10.md)

Lanjutan TabungKu Cloud dari pertemuan 9. Backend mendapat akun pengguna: register, login JWT, dan profil. Password disimpan sebagai hash Argon2. Setiap kegiatan kini punya pemilik (`user_id`), dan semua endpoint `/kegiatan` serta `/laporan` hanya membaca data pengguna yang login. Di Flutter dibuat halaman Login dan Daftar, token disimpan di `flutter_secure_storage`, dan `ApiClient` menambahkan header `Authorization` ke setiap request. Data kegiatan di UI masih dari SQLite; integrasi UI dengan API dilakukan di pertemuan 11.

## Struktur

```
pertemuan10/
├── docker-compose.yml          # + JWT_SECRET, ACCESS_TOKEN_MENIT, REFRESH_TOKEN_HARI
├── .env.example
├── scripts/uji_isolasi.sh      # bukti isolasi data (tugas)
├── backend/
│   ├── requirements.txt        # + PyJWT, pwdlib[argon2], python-multipart, email-validator, strawberry-graphql
│   ├── requirements-dev.txt    # pytest, httpx2 (hanya untuk tes)
│   ├── alembic/versions/
│   │   ├── 0001_buat_tabel_kegiatan.py
│   │   └── 0002_users_dan_pemilik_kegiatan.py
│   ├── app/
│   │   ├── config.py           # jwt_secret, jwt_algoritma, umur token
│   │   ├── models.py           # + User, Kegiatan.user_id
│   │   ├── schemas.py          # + UserCreate/UserOut, Token, RefreshInput, GantiPassword
│   │   ├── security.py         # hash Argon2, buat/baca token (access & refresh)
│   │   ├── deps.py             # get_current_user, get_user_opsional, DbSession, UserAktif
│   │   ├── layanan/            # logika kegiatan & laporan, dipakai REST dan GraphQL
│   │   │   ├── galat.py        # TidakDitemukan (404), InputTidakValid (400)
│   │   │   ├── kegiatan.py
│   │   │   └── laporan.py
│   │   ├── gql/                # GraphQL (Strawberry) di /graphql
│   │   │   ├── konteks.py      # db + user per request, butuh_login()
│   │   │   ├── types.py
│   │   │   └── schema.py       # Query, Mutation, penerjemah galat
│   │   └── routers/
│   │       ├── auth.py         # register, login, refresh, ganti-password, /users/me
│   │       ├── kegiatan.py     # difilter user_id; milik orang lain -> 404
│   │       └── laporan.py      # difilter user_id
│   └── tests/                  # pytest (SQLite di memori), + test_graphql.py
├── lib/
│   ├── models/pengguna.dart
│   ├── services/
│   │   ├── token_storage.dart  # TokenStorage, SecureTokenStorage, MemoryTokenStorage
│   │   ├── api_client.dart     # header Bearer, auto-refresh, auto-logout (tugas)
│   │   ├── auth_api.dart       # daftar, masuk, profil
│   │   ├── graphql_client.dart # POST /graphql lewat ApiClient, GraphqlException
│   │   ├── kegiatan_gql.dart   # KegiatanGql implements KegiatanApi
│   │   ├── laporan_gql.dart    # LaporanGql implements LaporanApi
│   │   └── beranda_gql.dart    # kegiatan + laporan harian dalam satu request
│   ├── state/sesi.dart         # pengguna (ValueNotifier), accessToken, refreshToken
│   ├── utils/validasi.dart     # validator form (latihan 3)
│   ├── widgets/
│   │   ├── dialog_api_url.dart # dipakai di Pengaturan dan Login
│   │   ├── field_password.dart # tombol tampilkan/sembunyikan
│   │   └── kotak_galat.dart
│   └── pages/
│       ├── login_page.dart
│       ├── register_page.dart
│       ├── pengaturan_page.dart  # + kartu akun dan tombol Keluar
│       └── beranda_page.dart     # + inisial pengguna di AppBar (latihan 4)
└── test/
    ├── auth_api_test.dart      # langkah H10
    ├── api_client_test.dart    # tugas
    ├── graphql_api_test.dart   # lapisan GraphQL (MockClient)
    ├── validasi_test.dart
    └── widget_auth_test.dart
```

## Menjalankan backend

```bash
cp .env.example .env
# Ganti JWT_SECRET dengan kunci acak:
python3 -c "import secrets; print(secrets.token_hex(32))"
docker compose up -d --build
docker compose logs api | grep alembic        # Running upgrade 0001 -> 0002, users dan pemilik kegiatan
docker compose exec api alembic current       # 0002 (head)
docker compose exec api alembic check         # No new upgrade operations detected.
```

- Swagger UI: http://localhost:8000/docs (tombol **Authorize**: isi *username* dengan email)
- Adminer: http://localhost:8081 (server `mysql`)

`docker compose up` berhenti dengan pesan jelas bila `JWT_SECRET` belum diisi di `.env`, dan API menolak menyala bila kuncinya kurang dari 32 karakter.

> Nama proyek Compose masih `tabungku`, jadi folder ini memakai volume MySQL yang sama dengan pertemuan 8–9. Migrasi `0002` menghapus kegiatan lama yang belum punya pemilik (sesuai modul). Setelah itu database berada di revisi `0002`, sehingga `docker compose up` di folder pertemuan 9 akan gagal (`Can't locate revision '0002'`). Untuk kembali ke pertemuan 9: `docker compose down -v` lalu jalankan dari folder pertemuan 9.

### Tes backend

```bash
docker compose exec api pip install -r requirements-dev.txt
docker compose exec api pytest            # 88 passed
```

Tes memakai SQLite di memori lewat `app.dependency_overrides`, sehingga data MySQL di container tidak tersentuh.

## Endpoint

| Method + URL | Login? | Aksi | Sukses | Gagal |
| --- | --- | --- | --- | --- |
| `POST /auth/register` | – | Buat akun (JSON `nama`, `email`, `password`) | 201 | 409, 422 |
| `POST /auth/login` | – | Form `username` (email) + `password` → `access_token` + `refresh_token` | 200 | 401, 403 |
| `POST /auth/refresh` | – | `{"refresh_token": ...}` → pasangan token baru | 200 | 401, 403, 422 |
| `GET /users/me` | ✓ | Profil tanpa `password_hash` | 200 | 401, 403 |
| `POST /auth/ganti-password` | ✓ | `password_lama` + `password_baru` (latihan 1) | 204 | 400, 401, 422 |
| `GET/POST /kegiatan`, `GET/PUT/PATCH/DELETE /kegiatan/{id}` | ✓ | CRUD milik sendiri; milik orang lain dibalas 404 | 200/201/204 | 401, 404, 422 |
| `GET /laporan/harian`, `GET /laporan/rentang` | ✓ | Hanya menghitung kegiatan milik sendiri | 200 | 400, 401, 422 |
| `GET /health` | – | Status API dan database | 200 | 503 |
| `POST /graphql` | ✓* | Query dan mutation kegiatan/laporan (lihat di bawah) | 200 | 401, 403 |

Token: access token 15 menit dan refresh token 7 hari (`ACCESS_TOKEN_MENIT`, `REFRESH_TOKEN_HARI` di `.env`). Payload memuat `sub`, `jenis` (`access`/`refresh`), `iat`, `exp`, dan `jti`.

### GraphQL

GraphQL ditambahkan di samping REST, bukan menggantikannya. Login, register, dan refresh tetap lewat `/auth/...`; GraphQL memakai access token yang sama. Kedua lapisan memanggil `app/layanan`, sehingga query SQL, aturan bisnis, dan isolasi data sama persis.

- GraphiQL: http://localhost:8000/graphql. Isi tab *Headers* dengan `{"Authorization": "Bearer <access_token>"}`.
- **Query:** `me`, `kegiatan(tanggal, tipe, selesai, q, urut, limit, offset) { total items {...} }`, `detail_kegiatan(id)` (null bila milik orang lain), `laporan_harian(tanggal)`, `laporan_rentang(mulai, sampai)`
- **Mutation:** `tambah_kegiatan(data)`, `ganti_kegiatan(id, data)`, `ubah_kegiatan(id, data)` (sebagian), `hapus_kegiatan(id)`
- Nama field snake_case (`auto_camel_case=False`), sama dengan JSON REST, agar `fromJson` di Flutter bisa dipakai ulang.

\* Aturan auth: tanpa header `Authorization`, query data dibalas galat `UNAUTHENTICATED` (HTTP 200) agar GraphiQL dan introspeksi tetap bisa dibuka. Token rusak/kedaluwarsa dibalas **HTTP 401** sebelum query dijalankan, sehingga `ApiClient` di Flutter tetap me-refresh token seperti pada REST. Galat lain ada di `errors[].extensions.code`: `NOT_FOUND`, `BAD_USER_INPUT` (beserta `detail` dari Pydantic), atau `INTERNAL_SERVER_ERROR` (pesan asli disamarkan, hanya dicatat di log server).

Di Flutter, `KegiatanGql` dan `LaporanGql` punya method dan hasil yang sama dengan `KegiatanApi`/`LaporanApi` (`implements`), jadi keduanya bisa saling menggantikan. Semua request lewat `ApiClient`, sehingga token dan auto-refresh tetap berlaku. Galat di `errors` dilempar sebagai `GraphqlException` (turunan `ApiException`) dengan `kode` setara REST: `NOT_FOUND` → 404, `BAD_USER_INPUT` → 422 (validasi) atau 400, `UNAUTHENTICATED` → 401. `BerandaGql.muat(tanggal)` memakai query di bawah ini.

Contoh: data Beranda (daftar + ringkasan) dalam satu request, yang di REST butuh dua.

```graphql
query Beranda($t: Date!) {
  kegiatan(tanggal: $t) { items { id judul nominal selesai } }
  laporan_harian(tanggal: $t) { tabungan pengeluaran_selesai }
}
```

## Hasil Uji Bagian G (Otorisasi)

Dijalankan dengan curl terhadap stack Docker (urutan sama dengan Swagger), database baru setelah migrasi `0002`.

| No | Langkah | Hasil yang diharapkan | Hasil yang didapat | Status |
| --- | --- | --- | --- | --- |
| 1 | `POST /auth/register` Budi, lalu Budi lagi | 201, lalu 409 `Email sudah terdaftar` | `201 {"id":1,"nama":"Budi","email":"budi@contoh.id","target_harian":20000}`, lalu (email `Budi@Contoh.id`) `409 {"detail":"Email sudah terdaftar"}` | Sesuai |
| 2 | Register dengan email `bukan-email` atau password `123` | 422 | `422` `loc: ["body","email"]` *An email address must have an @-sign*; `422` `loc: ["body","password"]` *String should have at least 8 characters* | Sesuai |
| 3 | Login dengan password salah | 401 `Email atau password salah` | `401 {"detail":"Email atau password salah"}`; email yang tidak terdaftar membalas pesan yang sama | Sesuai |
| 4 | `GET /kegiatan` tanpa Authorize | 401 `Not authenticated` | `401 {"detail":"Not authenticated"}`, header `www-authenticate: Bearer` | Sesuai |
| 5 | Login Budi, Authorize, `POST /kegiatan`, `GET /users/me` | 201; profil Budi tanpa `password_hash` | `201` kegiatan `id: 9`; `200 {"id":1,"nama":"Budi","email":"budi@contoh.id","target_harian":20000}` | Sesuai |
| 6 | Register dan login Ani, `GET /kegiatan` | `[]` | `200 []`, `x-total-count: 0` | Sesuai |
| 7 | Sebagai Ani, `DELETE /kegiatan/9` (milik Budi) | 404 dan data Budi tetap ada | `404 {"detail":"Kegiatan tidak ditemukan"}`; Budi `GET /kegiatan/9` → `200`, data utuh | Sesuai |
| 8 | Ubah satu huruf token lalu panggil `/users/me` | 401 | `401 {"detail":"Token tidak valid atau sudah kedaluwarsa"}` (diuji pada payload dan pada signature) | Sesuai |

Catatan skenario 7: id kegiatan pertama Budi adalah 9, bukan 1, karena `AUTO_INCREMENT` MySQL melanjutkan nomor kegiatan pertemuan 9 yang dihapus migrasi `0002`.

**Checkpoint G.** Di database, `password_hash` berawalan `$argon2id$v=19$m=65536,t=3,p=4` (97 karakter); password asli tidak tersimpan.

**Isi token (pengganti jwt.io).** Token tidak dikirim ke situs luar; payload di-*decode* base64 secara lokal:

```text
header : {"alg":"HS256","typ":"JWT"}
payload: {"sub":"1","jenis":"access","iat":1795998389,"exp":1795999289,"jti":"0b04cceb0c474dcabbb51c3a8d348540"}
```

`sub` dan `exp` terbaca tanpa kunci apa pun (`exp - iat` = 900 detik = 15 menit). Diverifikasi dengan `JWT_SECRET` yang benar: sah. Dengan kunci tebakan: `InvalidSignatureError: Signature verification failed`.

## Flutter

```bash
flutter pub get
flutter analyze     # No issues found!
flutter test        # 91 tes lulus
```

- Rute `'/'` memakai `ValueListenableBuilder<Pengguna?>`: `null` → `LoginPage`, selain itu `ShellPage`. `main()` memanggil `await muatSesi()` setelah pengaturan dimuat, jadi aplikasi yang dibuka ulang tetap dalam keadaan login.
- Token dan profil disimpan lewat `TokenStorage`: `SecureTokenStorage` (Keystore/Keychain) di aplikasi, `MemoryTokenStorage` di tes.
- `KegiatanApi`, `LaporanApi`, dan `AuthApi` memakai `ApiClient()` sebagai klien bawaan.
- Halaman Login punya tautan **Status server** dan tombol **Server: …** untuk mengganti alamat API sebelum login (di HP fisik, `10.0.2.2` tidak berlaku, sementara halaman Pengaturan baru bisa dibuka setelah login).
- Keluar (manual atau *auto-logout*) menutup semua halaman di atas `'/'`, sehingga Login langsung terlihat walaupun sedang membuka halaman lain.

### Checkpoint H di emulator Android

| Login (halaman awal) | Daftar: validasi password (latihan 3) |
| --- | --- |
| ![Login](docs/screenshots/login.png) | ![Validasi password](docs/screenshots/daftar-validasi-password.png) |

- Aplikasi dibuka di halaman Login: **sesuai** (tangkapan layar di atas).
- Daftar akun baru: aplikasi mengirim `POST /auth/register` (201), `POST /auth/login` (200), lalu `GET /users/me` (200) ke server; akun "Citra Lestari" tercatat di tabel `users` dengan hash Argon2.
- Perpindahan ke Hari Ini, tutup-buka aplikasi, dan Keluar **belum terekam di emulator**: emulator crash dua kali karena memori laptop hampir habis saat pengujian. Perilaku ini diuji dengan widget test (`test/widget_test.dart`, `test/widget_auth_test.dart`), dan alur yang sama perlu dicoba sekali lagi di emulator atau HP.

Saat menguji di emulator ditemukan satu bug yang sudah diperbaiki: tombol **Next** di keyboard pada field Password memindahkan fokus ke tombol mata, bukan ke field berikutnya. Tombol mata sekarang dikeluarkan dari urutan fokus (`ExcludeFocusTraversal`), dengan tes regresi di `widget_auth_test.dart`.
