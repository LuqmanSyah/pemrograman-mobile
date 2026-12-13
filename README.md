# Pemrograman Mobile

Tugas mata kuliah **Pemrograman Mobile** menggunakan **Flutter** (Dart).

- **Nama:** Luqman Syahreno
- **NIM:** 20240801016
- **Program Studi:** Teknik Informatika

## Daftar Pertemuan

| Pertemuan | Folder                       | Materi                                                                                 | Dokumentasi                                                                    |
| --------- | ---------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------ |
| 1         | [`pertemuan1/`](pertemuan1/) | Flutter fundamental, `StatelessWidget`, `StatefulWidget`, `setState`, dan layout dasar | [README](pertemuan1/README.md) · [Tugas](pertemuan1/docs/tugas-pertemuan-1.md) |
| 2         | [`pertemuan2/`](pertemuan2/) | Layout, `ListView`, model data, dan navigasi antarhalaman                              | [README](pertemuan2/README.md) · [Tugas](pertemuan2/docs/tugas-pertemuan-2.md) |
| 3         | [`pertemuan3/`](pertemuan3/) | Form input, validasi, `ChangeNotifier`, dan Provider                                   | [README](pertemuan3/README.md) · [Tugas](pertemuan3/docs/tugas-pertemuan-3.md) |
| 4         | [`pertemuan4/`](pertemuan4/) | Asynchronous, REST API, `FutureBuilder`, dan pengambilan data JSON                     | [README](pertemuan4/README.md) · [Tugas](pertemuan4/docs/tugas-pertemuan-4.md) |
| 5         | [`pertemuan5/`](pertemuan5/) | Penyimpanan lokal, SQLite, CRUD, dan `SharedPreferences`                               | [README](pertemuan5/README.md) · [Tugas](pertemuan5/docs/tugas-pertemuan-5.md) |
| 6         | [`pertemuan6/`](pertemuan6/) | Navigasi, animasi, theming, dan preferensi tema                                        | [README](pertemuan6/README.md) · [Tugas](pertemuan6/docs/tugas-pertemuan-6.md) |
| 7         | [`pertemuan7/`](pertemuan7/) | Mini proyek **TabungKu**: pencatat kegiatan dan tabungan dengan SQLite                 | [README](pertemuan7/README.md) · [Modul](pertemuan7/docs/modul-praktikum-flutter-pertemuan-7.md) |
| 8         | [`pertemuan8/`](pertemuan8/) | **TabungKu Cloud**: Docker Compose, MySQL, kerangka FastAPI, dan halaman status server | [README](pertemuan8/README.md) · [Modul](pertemuan8/docs/modul-praktikum-flutter-pertemuan-8.md) · [Tugas](pertemuan8/docs/tugas-pertemuan-8.md) |
| 9         | [`pertemuan9/`](pertemuan9/) | REST API CRUD dengan FastAPI, SQLAlchemy, dan Alembic; endpoint laporan dan lapisan API Flutter | [README](pertemuan9/README.md) · [Modul](pertemuan9/docs/modul-praktikum-flutter-pertemuan-9.md) · [Tugas](pertemuan9/docs/tugas-pertemuan-9.md) |
| 10        | [`pertemuan10/`](pertemuan10/) | Autentikasi JWT, hash Argon2, data per pengguna, login Flutter dengan secure storage, dan refresh token | [README](pertemuan10/README.md) · [Modul](pertemuan10/docs/modul-praktikum-flutter-pertemuan-10.md) · [Tugas](pertemuan10/docs/tugas-pertemuan-10.md) |

## Tugas

| Folder | Keterangan | Dokumentasi |
| ------ | ---------- | ----------- |
| [`tugas/tabungku_layout/`](tugas/tabungku_layout/) | Layout layar **Ringkasan Tabungan** TabungKu dengan widget dasar Flutter (tugas minggu 3) | [README](tugas/tabungku_layout/README.md) |

## UTS

Folder [`uts/`](uts/) berisi implementasi aplikasi kasir **Kasirku**
berdasarkan mockup. Aplikasi ini mensimulasikan alur transaksi kasir mulai
dari login, memilih produk, memilih metode pembayaran, pembayaran QRIS, hingga
menampilkan struk transaksi berhasil.

Fitur utama:

- Halaman login kasir.
- Antarmuka keranjang dan daftar produk.
- Pilihan pembayaran tunai dan QRIS.
- Simulasi pembayaran QRIS.
- Ringkasan dan struk transaksi.

Dokumentasi lengkap UTS tersedia di [README UTS](uts/README.md).

## Proyek Akhir

Folder [`project/`](project/) berisi **sistem POS dengan prediksi kebutuhan
stok** untuk studi kasus toko roti: aplikasi kasir Android (Flutter, MVVM),
API FastAPI (REST dan GraphQL), panel admin Laravel Filament, database MySQL,
pembayaran non-tunai melalui Midtrans (sandbox), dan model machine learning
yang memprediksi permintaan setiap produk sebagai dasar rekomendasi produksi.

Dokumentasi:

- [BRD](project/docs/BRD.md)
- [PRD](project/docs/PRD.md)
- [README proyek](project/README.md): arsitektur, struktur folder, dan status pengerjaan

## Struktur Folder

```
pemob/
├── README.md
├── pertemuan1/      # Flutter fundamental dan Kartu Perkenalan
├── pertemuan2/      # Layout, daftar data, navigasi, dan Daftar Kontak
├── pertemuan3/      # Form, validasi, Provider, dan Daftar Belanja
├── pertemuan4/      # Asynchronous, REST API, dan Daftar Postingan
├── pertemuan5/      # SQLite, SharedPreferences, dan Pencatat Pengeluaran
├── pertemuan6/      # Navigasi, animasi, theming, dan preferensi tema
├── pertemuan7/      # Mini proyek TabungKu (SQLite, SharedPreferences)
├── pertemuan8/      # TabungKu Cloud: Docker Compose, MySQL, FastAPI (backend/)
├── pertemuan9/      # REST API CRUD, Alembic, endpoint laporan, lapisan API Flutter
├── pertemuan10/     # Autentikasi JWT, data per pengguna, login dan refresh token
├── tugas/           # Tugas terpisah (TabungKu Layout)
├── uts/             # Implementasi mockup aplikasi kasir Kasirku
└── project/         # Proyek akhir: sistem POS dengan prediksi stok (docs/, backend/, admin/, mobile/)
```

Setiap folder pertemuan memiliki modul pada folder `docs/`, implementasi pada `lib/`, serta dokumentasi tugas masing-masing. Mulai pertemuan 8, folder pertemuan juga berisi `backend/` dan `docker-compose.yml`; cara menjalankannya ada di README pertemuan tersebut.
