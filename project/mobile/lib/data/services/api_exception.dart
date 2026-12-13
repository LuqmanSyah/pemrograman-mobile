import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/transaksi.dart';

/// Pesan yang dikirim backend saat akun dinonaktifkan admin (403). Bedanya
/// dengan 403 karena peran: yang ini membuat aplikasi keluar ke Login.
const pesanAkunNonaktif = 'Akun dinonaktifkan oleh admin';

/// Galat dari API dengan pesan yang siap ditampilkan ke pengguna.
class ApiException implements Exception {
  const ApiException(this.pesan, {this.kode});

  final String pesan;
  final int? kode;

  /// Membaca field `detail` dari respons FastAPI:
  /// - HTTPException -> {"detail": "Email atau password salah"}
  /// - galat berdata -> {"detail": {"pesan": "...", ...}} (DESAIN-TEKNIS 5.1)
  /// - validasi (422) -> {"detail": [{"loc": [...], "msg": "..."}]}
  factory ApiException.dariRespons(http.Response res) {
    var pesan = 'Server membalas kode ${res.statusCode}';
    final detail = bacaDetail(res.body);
    if (detail is String) {
      pesan = detail;
    } else if (detail case {'pesan': final String p}) {
      pesan = p;
    } else if (detail is List) {
      pesan = detail
          .whereType<Map<String, dynamic>>()
          .map((e) => '${e['msg']}'.replaceFirst('Value error, ', ''))
          .join('\n');
    }
    return ApiException(pesan, kode: res.statusCode);
  }

  /// Isi `detail` dari badan respons, atau null bila badan bukan JSON
  /// (misalnya halaman galat 502 dari proxy).
  static Object? bacaDetail(String body) {
    try {
      final json = jsonDecode(body);
      return json is Map<String, dynamic> ? json['detail'] : null;
    } on FormatException {
      return null;
    }
  }

  @override
  String toString() => pesan;
}

/// Balasan 409 `POST /transaksi`: stok satu atau beberapa produk tidak cukup
/// (US-08 KP 4). Tidak ada yang tersimpan di server.
class StokKurangException extends ApiException {
  const StokKurangException(super.pesan, this.produk) : super(kode: 409);

  final List<ProdukKurang> produk;
}

/// True bila [galat] terjadi sebelum balasan server diterima (koneksi putus,
/// batas waktu habis). Untuk request yang mengubah data, hasilnya tidak
/// pasti: server mungkin sudah menyimpannya.
bool galatJaringan(Object galat) =>
    galat is TimeoutException || galat is http.ClientException;

/// Pesan galat yang siap ditampilkan untuk galat apa pun dari lapisan data.
String pesanGalat(Object galat) => switch (galat) {
  ApiException(:final pesan) => pesan,
  TimeoutException() => 'Server tidak merespons. Coba lagi sebentar lagi.',
  http.ClientException() =>
    'Tidak dapat terhubung ke server. Periksa koneksi internet.',
  _ => 'Terjadi kesalahan. Coba lagi.',
};

/// Mengembalikan [res] bila kodenya 2xx; selain itu melempar [ApiException].
http.Response cekRespons(http.Response res) {
  if (res.statusCode < 200 || res.statusCode >= 300) {
    throw ApiException.dariRespons(res);
  }
  return res;
}
