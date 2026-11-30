# Latihan Mandiri dan Tugas Praktikum Flutter Pertemuan 10

## Identitas

- **Nama:** Luqman Syahreno
- **NIM:** 20240801016
- **Program Studi:** Teknik Informatika
- **Mata Kuliah:** Pemrograman Mobile
- **Pertemuan:** 10 - Autentikasi JWT dan Data per Pengguna

Hasil praktikum Bagian A–H dan tabel uji Bagian G ada di [README.md](../README.md#hasil-uji-bagian-g-otorisasi).

---

## Latihan Mandiri

### 1. `POST /auth/ganti-password`

Endpoint di [`routers/auth.py`](../backend/app/routers/auth.py) memakai dependency `UserAktif`, jadi wajib login. Badannya skema `GantiPassword` di [`schemas.py`](../backend/app/schemas.py):

```json
{"password_lama": "rahasia456", "password_baru": "rahasiaBaru789"}
```

- `password_baru` memakai aturan yang sama dengan register (8–72 karakter, ada huruf dan angka; lihat latihan 3) dan harus berbeda dari `password_lama`.
- Password lama yang salah dibalas **400**, bukan 401. Tokennya sah, dan 401 dipakai `ApiClient` sebagai tanda untuk me-refresh token (tugas). Kalau dibalas 401, salah ketik password lama akan memicu refresh yang tidak perlu.
- Berhasil dibalas **204** tanpa badan.

| Permintaan (sebagai Ani) | Hasil |
| --- | --- |
| Tanpa token | `401 {"detail":"Not authenticated"}` |
| `password_lama` salah | `400 {"detail":"Password lama salah"}` |
| `password_baru` sama dengan yang lama | `422` *Value error, password baru harus berbeda dari password lama* |
| `password_baru: "rahasiabaru"` (tanpa angka) | `422` *Value error, password harus mengandung minimal satu huruf dan satu angka* |
| Data benar | `204` |
| Login dengan password lama | `401 {"detail":"Email atau password salah"}` |
| Login dengan password baru | `200` |

Catatan: JWT bersifat *stateless*, jadi token yang sudah terbit sebelum password diganti tetap berlaku sampai kedaluwarsa. Mencabutnya butuh data di server (misalnya kolom `password_diganti_pada` yang dibandingkan dengan `iat`).

### 2. `ACCESS_TOKEN_MENIT=1`

Langkah: ubah `.env` menjadi `ACCESS_TOKEN_MENIT=1`, `docker compose up -d api` (container dibuat ulang dengan env baru), login, tunggu 65 detik, lalu panggil `/users/me` dengan token yang sama.

```text
07:27:29 login; payload: umur 60 detik
07:27:29 /users/me segera: {"id":1,"nama":"Budi",...} [200]
07:28:34 /users/me setelah 65 detik:
HTTP/1.1 401 Unauthorized
www-authenticate: Bearer
{"detail":"Token tidak valid atau sudah kedaluwarsa"}

07:28:34 refresh token masih berlaku: [200]
```

Pesan yang muncul: **401 `Token tidak valid atau sudah kedaluwarsa`** dengan header `WWW-Authenticate: Bearer`.

- PyJWT membandingkan klaim `exp` dengan jam server dan melempar `ExpiredSignatureError`, turunan `InvalidTokenError`.
- `get_current_user` mengubahnya menjadi 401 dengan pesan yang sama untuk token kedaluwarsa maupun token palsu, sehingga klien tidak mendapat petunjuk tambahan.
- Refresh token (7 hari) masih berlaku, jadi `POST /auth/refresh` tetap membalas 200. Inilah yang dimanfaatkan `ApiClient` pada tugas: pengguna tidak perlu login ulang setiap kali access token kedaluwarsa.

Setelah pengamatan, `.env` dikembalikan ke `ACCESS_TOKEN_MENIT=15`.

### 3. Validasi password: minimal satu huruf dan satu angka

**Pydantic** ([`schemas.py`](../backend/app/schemas.py)): tipe `PasswordKuat` dipakai `UserCreate.password` dan `GantiPassword.password_baru`.

```python
PasswordKuat = Annotated[
    str,
    Field(min_length=PASSWORD_MIN, max_length=PASSWORD_MAKS),
    AfterValidator(cek_kekuatan_password),
]
```

Panjang dicek lebih dulu, lalu `cek_kekuatan_password` memastikan ada `[A-Za-z]` dan `[0-9]`:

| Password | Hasil `POST /auth/register` |
| --- | --- |
| `hanyahuruf` | `422` *password harus mengandung minimal satu huruf dan satu angka* |
| `12345678` | `422` (pesan sama) |
| `123` | `422` *String should have at least 8 characters* |
| `rahasia123` | `201` |

**Flutter** ([`lib/utils/validasi.dart`](../lib/utils/validasi.dart)): `validasiPasswordBaru` memakai aturan yang sama dan dipasang di field Password halaman Daftar. Halaman Login hanya memeriksa password tidak kosong (`validasiPasswordMasuk`), agar akun yang dibuat sebelum aturan ini tetap bisa masuk.

![Validasi password di halaman Daftar](screenshots/daftar-validasi-password.png)

Diuji di [`test/validasi_test.dart`](../test/validasi_test.dart), [`test/widget_auth_test.dart`](../test/widget_auth_test.dart), dan [`backend/tests/test_auth.py`](../backend/tests/test_auth.py).

### 4. Inisial nama di AppBar Hari Ini

[`beranda_page.dart`](../lib/pages/beranda_page.dart) menambahkan `CircleAvatar` di `actions` AppBar, dibungkus `ValueListenableBuilder<Pengguna?>` agar ikut berubah saat pengguna berganti. Tooltip-nya berisi nama dan email.

`inisialNama()` di [`utils/format.dart`](../lib/utils/format.dart) mengambil huruf pertama kata pertama dan kata terakhir:

| Nama | Inisial |
| --- | --- |
| `Budi Santoso` | `BS` |
| `ani` | `A` |
| `  budi   setiawan  putra ` | `BP` |
| `Ñandú` | `Ñ` |
| `""` (kosong) | `?` |

Inisial yang sama dipakai di kartu akun halaman Pengaturan (`Pengguna.inisial`).

---

## Tugas: Refresh Token

### Ketentuan

- [x] Backend: access token 15 menit dan refresh token 7 hari, diatur lewat `.env` (`ACCESS_TOKEN_MENIT`, `REFRESH_TOKEN_HARI`).
- [x] Payload memuat `"jenis": "access"` atau `"refresh"`; `get_current_user` menolak refresh token.
- [x] Login membalas `access_token` + `refresh_token`.
- [x] `POST /auth/refresh {"refresh_token": "..."}` membalas pasangan token baru, menolak access token (401) dan akun nonaktif (403).
- [x] Flutter `ApiClient`: bila 401, minta token baru ke `/auth/refresh`, simpan, lalu ulangi request **sekali**.
- [x] Refresh ditolak → `hapusSesi()` → aplikasi kembali ke Login (*auto-logout*).
- [x] Server tidak dapat dihubungi saat refresh → sesi dipertahankan.
- [x] Beberapa request yang gagal bersamaan hanya memicu **satu** refresh (`Future` refresh disimpan di variabel `static`).
- [x] 401 dari `/auth/login` tidak memicu refresh.
- [x] Unit test untuk setiap perilaku (backend `pytest` dan Flutter `MockClient`).
- [x] Bukti isolasi data: skrip curl [`scripts/uji_isolasi.sh`](../scripts/uji_isolasi.sh).

### Berkas yang Diubah

| Berkas | Perubahan |
| --- | --- |
| [`backend/app/config.py`](../backend/app/config.py) | `access_token_menit = 15`, `refresh_token_hari = 7`; `jwt_secret` minimal 32 karakter |
| [`backend/app/security.py`](../backend/app/security.py) | `buat_access_token`, `buat_refresh_token` (klaim `jenis` dan `jti`); `baca_token(token, jenis)` menolak jenis yang salah |
| [`backend/app/deps.py`](../backend/app/deps.py) | `get_current_user` hanya menerima access token; `pastikan_aktif()` dipakai bersama login, refresh, dan dependency |
| [`backend/app/routers/auth.py`](../backend/app/routers/auth.py) | Login membalas pasangan token; `POST /auth/refresh`; `POST /auth/ganti-password` (latihan 1) |
| [`backend/app/schemas.py`](../backend/app/schemas.py) | `Token.refresh_token`, `RefreshInput`, `GantiPassword`, `PasswordKuat` (latihan 3) |
| [`docker-compose.yml`](../docker-compose.yml), [`.env.example`](../.env.example) | `ACCESS_TOKEN_MENIT`, `REFRESH_TOKEN_HARI`; `JWT_SECRET` wajib diisi |
| [`backend/tests/`](../backend/tests/) | 55 tes pytest (auth, refresh, isolasi) |
| [`lib/services/api_client.dart`](../lib/services/api_client.dart) | Auto-refresh, ulangi sekali, auto-logout, satu refresh bersamaan |
| [`lib/state/sesi.dart`](../lib/state/sesi.dart) | `refreshToken`, `simpanToken()`; `simpanSesi(..., refresh:)` |
| [`lib/services/auth_api.dart`](../lib/services/auth_api.dart) | `masuk()` menyimpan `refresh_token` |
| [`lib/main.dart`](../lib/main.dart) | Saat `pengguna` menjadi `null`, semua halaman di atas `'/'` ditutup (auto-logout dari halaman mana pun) |
| [`test/api_client_test.dart`](../test/api_client_test.dart) | 14 tes `MockClient` |
| [`scripts/uji_isolasi.sh`](../scripts/uji_isolasi.sh) | Bukti isolasi data |

### Backend

Isi token dari login (di-*decode* tanpa kunci):

```text
access : {"sub":"2","jenis":"access", "iat":..., "exp": iat + 15 menit, "jti":"..."}
refresh: {"sub":"2","jenis":"refresh","iat":1795998417,"exp":1796603217,"jti":"edab47..."}   # 7,0 hari
```

`jti` (*JWT ID*, `uuid4`) membuat setiap token unik. Tanpa klaim ini, dua token untuk pengguna yang sama yang dibuat pada detik yang sama akan identik, sehingga refresh yang terjadi tepat setelah login mengembalikan token yang sama persis.

`baca_token(token, jenis)` mewajibkan klaim `sub`, `exp`, dan `jenis` (`options={"require": [...]}`), lalu menolak bila `jenis` tidak cocok. Akibatnya:

| Permintaan | Hasil |
| --- | --- |
| `POST /auth/refresh` dengan refresh token | `200`, `access_token` dan `refresh_token` baru (keduanya berbeda dari yang lama); access token baru dapat membuka `/users/me` |
| `POST /auth/refresh` dengan **access** token | `401 {"detail":"Refresh token tidak valid atau sudah kedaluwarsa"}` |
| `GET /users/me` dengan **refresh** token | `401 {"detail":"Token tidak valid atau sudah kedaluwarsa"}` |
| `POST /auth/refresh` dengan `abc.def.ghi` | `401` |
| `POST /auth/refresh` dengan `{}` | `422` `loc: ["body","refresh_token"]` |
| Token tanpa klaim `jenis` (format praktikum Bagian C) | `401` untuk refresh maupun `/users/me` |
| Akun Ani dinonaktifkan (`UPDATE users SET aktif = 0`) | refresh `403`, `/users/me` `403`, login `403` `{"detail":"Akun dinonaktifkan oleh admin"}` |

Refresh token tidak dicatat di database, jadi refresh token lama tetap berlaku sampai `exp` walaupun sudah ditukar. Akun nonaktif tetap terblokir karena kolom `aktif` diperiksa di setiap refresh dan setiap request.

### Flutter `ApiClient`

```text
request ──► _inner.send ──► bukan 401 ─────────────────────────────► kembalikan
                              │ 401 dan token sesi dipasang, bukan /auth/login
                              ▼
               accessToken sudah berganti? ── ya ──► ulangi sekali dengan token baru
                              │ tidak
                              ▼
               _refreshBerjalan ??= _refresh()   (static: dipakai bersama)
                 ├─ 200          → simpanToken() → ulangi sekali
                 ├─ 401 / 403    → hapusSesi()   → kembalikan 401 asli (Login tampil)
                 └─ galat jaringan / timeout / 5xx → sesi tetap → kembalikan 401 asli
```

Keputusan desain:

- **Mengulang request.** `http.BaseRequest` hanya bisa dikirim sekali. Sebelum dikirim, `ApiClient` menyalin `http.Request` (method, URL, header, `bodyBytes`), lalu memasang token baru di salinan itu. `MultipartRequest`/`StreamedRequest` tidak diulang karena badannya hanya bisa dibaca sekali.
- **Ulangi hanya sekali.** Bila salinan juga dibalas 401, respons itu dikembalikan apa adanya, jadi tidak ada perulangan tanpa akhir.
- **Satu refresh.** `static Future<bool>? _refreshBerjalan` dibagi oleh semua instance `ApiClient` (`KegiatanApi`, `LaporanApi`, ...). Ada juga kasus yang tidak tertangani oleh `Future` bersama saja: 401 yang baru tiba *setelah* refresh selesai. Untuk itu `ApiClient` membandingkan token yang dikirim dengan `accessToken` sekarang. Bila sudah berbeda, request langsung diulang tanpa refresh kedua.
- **Ditolak vs tidak terhubung.** Hanya 401 dan 403 dari `/auth/refresh` yang dianggap penolakan (token kedaluwarsa/palsu atau akun nonaktif). Galat jaringan, timeout, 5xx, dan balasan 200 yang tidak berisi pasangan token tidak menghapus sesi.
- **Tanpa refresh token** (sesi lama) → langsung `hapusSesi()` tanpa memanggil server.
- **Keluar saat refresh berjalan.** Bila sesi berganti selama menunggu `/auth/refresh`, hasilnya dibuang agar sesi yang sudah dihapus tidak hidup lagi.
- **Header dari pemanggil tidak ditimpa.** `AuthApi.profil(token)` mengirim token yang baru diterima saat login; `ApiClient` tidak menggantinya dan tidak me-refresh request seperti itu.
- **Pengecualian path.** 401 dari `/auth/login`, `/auth/register`, dan `/auth/refresh` tidak memicu refresh.
- **Badan 401 dibaca ke memori** sebelum refresh, sehingga koneksi bebas dan respons asli masih utuh bila perlu dikembalikan.
- **Auto-logout dari halaman mana pun.** `TabungKu` mendengarkan `pengguna`. Saat nilainya menjadi `null`, semua halaman di atas `'/'` ditutup, jadi Login langsung tampil walaupun pengguna sedang membuka halaman Cari atau form.

### Unit Test

**Backend** (`docker compose exec api pytest` → **55 passed**):

| Berkas | Jumlah | Yang diuji |
| --- | --- | --- |
| [`tests/test_auth.py`](../backend/tests/test_auth.py) | 25 | Register (201, 409 tanpa peduli huruf besar, 422, hash `$argon2id$`), login (form, pesan sama untuk email/password salah), `/users/me` (401, token diubah, kunci lain, kedaluwarsa, akun nonaktif 403), ganti password (latihan 1), validasi huruf + angka (latihan 3) |
| [`tests/test_refresh.py`](../backend/tests/test_refresh.py) | 13 | Klaim `jenis`, umur 15 menit / 7 hari, pasangan token baru, tolak access token, `get_current_user` tolak refresh token, token rusak/kedaluwarsa/tanpa `jenis`, akun nonaktif 403, pengguna terhapus 401, `jti` unik |
| [`tests/test_isolasi.py`](../backend/tests/test_isolasi.py) | 17 | Semua endpoint data wajib login; Ani mendapat 404 untuk GET/PUT/PATCH/DELETE kegiatan Budi dan data Budi utuh; 404 sama untuk id orang lain dan id tidak ada; `user_id` di badan request diabaikan; laporan hanya menghitung milik sendiri |

Tes memakai SQLite di memori (`dependency_overrides[get_db]`), jadi tidak menyentuh MySQL.

**Flutter** (`flutter test` → **91 lulus**, `flutter analyze` → tanpa masalah):

| Berkas | Jumlah | Yang diuji |
| --- | --- | --- |
| [`test/api_client_test.dart`](../test/api_client_test.dart) | 14 | **Tugas.** Refresh lalu ulangi sekali (token baru di memori dan storage); POST diulang dengan badan sama; tetap 401 setelah refresh tidak diulang lagi; tanpa sesi tidak refresh; refresh ditolak 401/403 → logout; tanpa refresh token → logout tanpa ke server; keluar saat refresh berjalan; galat jaringan, 500, dan balasan rusak → sesi tetap; tiga request bersamaan → satu refresh; 401 yang tiba setelah refresh → diulang tanpa refresh kedua; 401 dari `/auth/login` tidak memicu refresh |
| [`test/auth_api_test.dart`](../test/auth_api_test.dart) | 14 | **Langkah H10.** Login mengirim form dan menyimpan sesi; login salah (401) dan akun nonaktif (403) tidak menyimpan sesi; daftar mengirim JSON; 409; sesi dipulihkan dari storage; storage kosong/profil rusak; `hapusSesi` mengosongkan semuanya; `ApiClient` menambah header, tidak menambah saat belum login, tidak menimpa header pemanggil |
| [`test/widget_auth_test.dart`](../test/widget_auth_test.dart) | 8 | Login: form kosong tidak dikirim, tombol mata, loading lalu sesi tersimpan, pesan galat server; Daftar: validasi password dan konfirmasi, tombol Next ke field berikutnya, daftar langsung masuk ke Hari Ini; Pengaturan: kartu akun, Keluar dengan konfirmasi |
| [`test/widget_test.dart`](../test/widget_test.dart) | 4 | Belum login → Login; sudah login → navigasi dan inisial di AppBar; login/keluar mengganti halaman; auto-logout menutup halaman yang terbuka |
| [`test/validasi_test.dart`](../test/validasi_test.dart) | 7 | Validator form (latihan 3) dan `inisialNama` (latihan 4) |

Tes `api_client_test.dart` juga dicek dengan **uji mutasi**: logika diubah sementara untuk memastikan tes benar-benar gagal bila perilakunya rusak.

| Mutasi pada `ApiClient` | Tes yang gagal |
| --- | --- |
| Refresh tidak dibagi (tanpa `??=` dan tanpa cek token sudah berganti) | 2 tes "satu refresh" |
| `/auth/login` tidak dikecualikan | "401 dari /auth/login tidak memicu refresh" |
| Galat jaringan saat refresh ikut logout | "galat jaringan" |

### Bukti Isolasi Data

[`scripts/uji_isolasi.sh`](../scripts/uji_isolasi.sh) membuat dua akun baru (email unik setiap kali dijalankan), lalu A mencoba membaca, mengubah, dan menghapus kegiatan B. Skrip hanya membutuhkan `bash` dan `curl`, dan keluar dengan kode 0 bila semua langkah sesuai.

```text
$ ./scripts/uji_isolasi.sh
API: http://localhost:8000
A = ani.1796000905@contoh.id
B = budi.1796000905@contoh.id

Persiapan
  [OK]    daftar ani.1796000905                          -> 201
  [OK]    daftar budi.1796000905                         -> 201
  [OK]    B  POST   /kegiatan                            -> 201 (id 11)

A mencoba membaca kegiatan B
  [OK]    A  GET    /kegiatan                            -> 200 []
  [OK]    A  GET    /kegiatan/11                         -> 404 {"detail":"Kegiatan tidak ditemukan"}
  [OK]    A  GET    /laporan/harian?tanggal=2026-10-06   -> 200 (jumlah_kegiatan 0)

A mencoba mengubah kegiatan B
  [OK]    A  PUT    /kegiatan/11                         -> 404 {"detail":"Kegiatan tidak ditemukan"}
  [OK]    A  PATCH  /kegiatan/11                         -> 404 {"detail":"Kegiatan tidak ditemukan"}

A mencoba menghapus kegiatan B
  [OK]    A  DELETE /kegiatan/11                         -> 404 {"detail":"Kegiatan tidak ditemukan"}

Kegiatan B tetap utuh
  [OK]    B  GET    /kegiatan/11                         -> 200
  [OK]    judul "Makan siang milik B", selesai true (tidak berubah)
  [OK]    -  GET    /kegiatan/11 tanpa token             -> 401 {"detail":"Not authenticated"}

HASIL: semua langkah sesuai. A tidak dapat membaca, mengubah, maupun menghapus kegiatan B.
```

Isolasi yang sama juga diuji otomatis di [`backend/tests/test_isolasi.py`](../backend/tests/test_isolasi.py), termasuk upaya A membuat kegiatan dengan `"user_id": <id B>` di badan request (diabaikan; pemilik selalu diambil dari token).

## Cara Menguji Ulang

Dari folder `pertemuan10/`:

```bash
cp .env.example .env    # lalu isi JWT_SECRET
docker compose up -d --build
./scripts/uji_isolasi.sh

# Tes backend
docker compose exec api pip install -r requirements-dev.txt
docker compose exec api pytest

# Tes Flutter
flutter test
```

Pada pertemuan ini halaman Hari Ini, Laporan, dan Cari masih membaca SQLite, jadi belum ada aksi di UI yang memicu auto-refresh. Perilakunya dibuktikan lewat `test/api_client_test.dart`. Setelah UI memakai `KegiatanApi`/`LaporanApi` (pertemuan 11), auto-refresh bisa dicoba manual: set `ACCESS_TOKEN_MENIT=1`, `docker compose up -d api`, login, tunggu lebih dari 1 menit, lalu buka halaman yang memuat data. Di log API akan terlihat `401`, `POST /auth/refresh 200`, lalu request yang sama `200`.
