# Aplikasi Android POS (Flutter)

Aplikasi kasir dan dashboard pemilik untuk sistem POS. Arsitektur MVVM:
`lib/ui/<fitur>/` berisi pasangan View dan ViewModel, `lib/data/` berisi
repository dan service (REST dan GraphQL), dan `lib/core/` berisi konfigurasi
serta utilitas bersama.

> Status: kode di `lib/` masih UI Kasirku dari UTS dan akan disusun ulang ke
> struktur MVVM pada tahap M4.

Menjalankan (emulator Android memakai alamat `10.0.2.2`):

```sh
flutter run --dart-define=API_URL=http://10.0.2.2:8000
# HP fisik di Wi-Fi yang sama dengan laptop:
flutter run --dart-define=API_URL=http://IP-LAPTOP:8000
```
