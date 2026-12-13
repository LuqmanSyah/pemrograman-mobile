# Pengujian M1: akun, login, dan peran

Pengujian tahap M1 mencakup tiga bagian yang sudah dibangun: API FastAPI (auth JWT, peran, refresh token), panel admin Filament (kelola akun aplikasi), dan aplikasi Android (login, navigasi per peran, profil). Pengujian dilakukan pada 13 Desember 2026 dengan seluruh layanan berjalan lewat Docker Compose (MySQL 8.4, API, panel, Adminer).

## Ringkasan hasil

| Jenis uji | Alat | Hasil |
|---|---|---|
| Unit dan integrasi API | pytest (SQLite in-memory) | 37 lulus |
| Fitur panel admin | PHPUnit + Livewire, MySQL Compose | 16 lulus (81 asersi) |
| Unit dan widget aplikasi | flutter test | 36 lulus, `flutter analyze` tanpa temuan |
| Uji manual panel | Chrome headless (Playwright) | 14 skenario sesuai harapan |
| Uji manual aplikasi | Emulator Android (Pixel 7, API 36) | 13 skenario sesuai harapan |

Uji manual memakai dua akun contoh yang dibuat dari panel: **Rina Wulandari** (kasir, `rina@tokorotisenja.id`) dan **Sari Pratiwi** (pemilik, `sari@tokorotisenja.id`).

## A. Panel admin (web)

| No | Skenario | Hasil yang diharapkan | Status |
|---|---|---|---|
| 1 | Buka panel di `localhost:8080` | Halaman login admin tampil | Lulus |
| 2 | Login dengan password salah | Pesan "Kredensial yang diberikan tidak dapat ditemukan." | Lulus |
| 3 | Login dengan akun admin | Masuk ke Dasbor | Lulus |
| 4 | Buka menu Pengguna aplikasi | Daftar akun (awalnya "Tidak ada data yang ditemukan") | Lulus |
| 5 | Buat akun kasir Rina | Akun tersimpan, status Aktif | Lulus |
| 6 | Buat akun dengan email yang sudah dipakai dan password lemah | Ditolak dengan pesan validasi berbahasa Indonesia | Lulus |
| 7 | Tab Kasir | Hanya akun kasir yang tampil | Lulus |
| 8 | Atur ulang password Rina | Notifikasi "Password diperbarui" | Lulus |
| 9 | Nonaktifkan Rina | Muncul konfirmasi, lalu status berubah Nonaktif | Lulus |
| 10 | Aktifkan lagi Rina | Status kembali Aktif | Lulus |

| | |
|---|---|
| ![Login panel](panel/01-login.png) 1. Halaman login panel | ![Login gagal](panel/02-login-gagal.png) 2. Password salah ditolak |
| ![Dasbor](panel/03-dashboard.png) 3. Dasbor setelah login | ![Daftar awal](panel/04-pengguna-awal.png) 4. Daftar akun masih kosong |
| ![Form buat akun](panel/05-buat-akun-form.png) 5a. Form "Buat akun" | ![Akun Rina dibuat](panel/06-setelah-buat-rina.png) 5b. Akun Rina tersimpan |
| ![Daftar akun](panel/06b-daftar-akun.png) 5c. Daftar berisi kasir dan pemilik | ![Validasi](panel/07-validasi-email-ganda-password-lemah.png) 6. Email ganda dan password lemah ditolak |
| ![Tab kasir](panel/08-tab-kasir.png) 7. Tab Kasir | ![Menu aksi](panel/09-menu-aksi.png) Menu aksi per akun |
| ![Atur ulang password](panel/10-atur-ulang-password.png) 8a. Modal atur ulang password | ![Password diperbarui](panel/11-password-diperbarui.png) 8b. Notifikasi berhasil |
| ![Konfirmasi nonaktifkan](panel/12-konfirmasi-nonaktifkan.png) 9a. Konfirmasi penonaktifan | ![Rina nonaktif](panel/13-rina-nonaktif.png) 9b. Rina berstatus Nonaktif |
| ![Rina aktif lagi](panel/14-rina-aktif-lagi.png) 10. Rina diaktifkan kembali | |

Catatan: kolom **Login terakhir** Rina terisi "13 Des 2026, 20.39" setelah Rina login dari aplikasi. Kolom ini diisi oleh API setiap kali login berhasil, sehingga admin bisa melihat akun mana yang masih dipakai. Waktunya sudah WIB.

## B. Aplikasi Android

| No | Skenario | Hasil yang diharapkan | Status |
|---|---|---|---|
| 1 | Buka aplikasi pertama kali | Layar login (M01) | Lulus |
| 2 | Tekan Masuk dengan isian kosong | "Email wajib diisi" dan "Password wajib diisi" | Lulus |
| 3 | Login dengan password salah | Banner "Email atau password salah" | Lulus |
| 4 | Login sebagai kasir | Masuk ke tab Kasir; nav bawah berisi Kasir, Riwayat, Stok, Profil | Lulus |
| 5 | Pindah ke tab Riwayat | Judul "Riwayat transaksi" (isi dikerjakan di M4) | Lulus |
| 6 | Buka Profil kasir | Inisial, nama, peran, email, versi aplikasi, tombol Keluar | Lulus |
| 7 | Tutup paksa lalu buka lagi aplikasi | Langsung masuk tanpa login ulang (sesi dipulihkan dari penyimpanan aman) | Lulus |
| 8 | Admin menonaktifkan Rina, lalu aplikasi dibuka lagi | Sesi ditolak server, aplikasi kembali ke layar login | Lulus |
| 9 | Rina mencoba login lagi | Banner "Akun dinonaktifkan oleh admin" | Lulus |
| 10 | Login sebagai pemilik | Masuk ke Dashboard; nav bawah berisi Dashboard, Kasir, Prediksi, Stok, Profil | Lulus |
| 11 | Pindah ke tab Prediksi | Judul "Prediksi" (isi dikerjakan di M5) | Lulus |
| 12 | Buka Profil pemilik | Data Sari dengan peran Pemilik | Lulus |
| 13 | Tekan Keluar | Token dihapus, kembali ke layar login kosong | Lulus |

| | | | |
|---|---|---|---|
| <img src="mobile/01-login.png" width="200"><br>1. Layar login | <img src="mobile/02-validasi-kosong.png" width="200"><br>2. Validasi isian kosong | <img src="mobile/03-password-salah.png" width="200"><br>3. Password salah | <img src="mobile/04-kasir-beranda.png" width="200"><br>4. Kasir berhasil masuk |
| <img src="mobile/05-kasir-tab-riwayat.png" width="200"><br>5. Tab Riwayat | <img src="mobile/06-kasir-profil.png" width="200"><br>6. Profil kasir | <img src="mobile/07-sesi-dipulihkan.png" width="200"><br>7. Sesi dipulihkan | <img src="mobile/08-sesi-ditolak-kembali-login.png" width="200"><br>8. Sesi ditolak, kembali ke login |
| <img src="mobile/09-akun-nonaktif.png" width="200"><br>9. Akun nonaktif | <img src="mobile/10-pemilik-dashboard.png" width="200"><br>10. Pemilik berhasil masuk | <img src="mobile/11-pemilik-tab-prediksi.png" width="200"><br>11. Tab Prediksi | <img src="mobile/12-pemilik-profil.png" width="200"><br>12. Profil pemilik |
| <img src="mobile/13-setelah-keluar.png" width="200"><br>13. Setelah keluar | | | |

## Penjelasan singkat

- **Pesan login salah dibuat sama** untuk email yang tidak terdaftar dan password yang salah, agar orang lain tidak bisa menebak email mana yang terdaftar. Status nonaktif baru diberitahukan setelah password terbukti benar.
- **Penonaktifan berlaku seketika.** Peran dan status aktif dibaca dari database pada setiap permintaan, bukan disimpan di token. Akibatnya, token Rina yang masih berlaku tetap ditolak begitu admin menonaktifkannya (skenario B8), dan aplikasi langsung menghapus sesinya.
- **Sesi bertahan saat aplikasi ditutup.** Access token dan refresh token disimpan di `flutter_secure_storage`. Bila access token kedaluwarsa, aplikasi memperbaruinya sekali lewat `/auth/refresh` lalu mengulang permintaan, tanpa meminta pengguna login lagi.
- **Navigasi mengikuti peran** sesuai PRD 9.1. Pemilik tidak punya tab Riwayat; riwayat akan dibuka dari Dashboard. Tab selain Profil masih berupa penanda tahap ("dikerjakan pada tahap M4/M5").
- **Akun dibuat admin**, sesuai keputusan tanpa daftar mandiri. Password di-hash Argon2id oleh Laravel dan diverifikasi oleh FastAPI. Uji otomatis API juga memeriksa hash yang dibuat PHP.

## Lingkungan uji

- Docker Compose: MySQL 8.4 (zona waktu +07:00), API FastAPI di port 8000, panel Filament (FrankenPHP) di port 8080.
- Emulator Android Pixel 7, API 36, aplikasi debug `com.tokorotisenja.pos`, alamat API `http://10.0.2.2:8000`.
- Chrome headless 1440×900 untuk tangkapan layar panel.
