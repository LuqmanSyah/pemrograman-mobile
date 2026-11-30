import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../models/pengguna.dart';
import '../services/token_storage.dart';

/// Kunci di penyimpanan aman.
const kunciAccessToken = 'access_token';
const kunciRefreshToken = 'refresh_token';
const kunciProfil = 'profil';

/// Pengguna yang sedang login; null berarti belum login.
///
/// Polanya sama dengan `versiData` pertemuan 7: widget mendengarkan
/// perubahan nilainya (rute '/' berganti antara Login dan ShellPage).
final pengguna = ValueNotifier<Pengguna?>(null);

/// Access token di memori agar tidak membaca storage di setiap request.
String? accessToken;

/// Refresh token (tugas): ditukar dengan access token baru lewat
/// `POST /auth/refresh` ketika access token kedaluwarsa.
String? refreshToken;

/// Diganti `MemoryTokenStorage` di unit test.
TokenStorage penyimpanToken = SecureTokenStorage();

/// Memulihkan sesi dari storage saat aplikasi dibuka.
///
/// Bila storage tidak dapat dibaca (misalnya kunci Keystore hilang setelah
/// aplikasi dipulihkan dari backup) atau profil rusak, sesi dihapus sehingga
/// aplikasi dibuka di halaman Login, bukan crash.
Future<void> muatSesi() async {
  try {
    final token = await penyimpanToken.baca(kunciAccessToken);
    final profil = await penyimpanToken.baca(kunciProfil);
    if (token == null || profil == null) {
      _kosongkanMemori();
      return;
    }
    final p = Pengguna.fromJson(jsonDecode(profil) as Map<String, dynamic>);
    accessToken = token;
    refreshToken = await penyimpanToken.baca(kunciRefreshToken);
    pengguna.value = p;
  } catch (_) {
    try {
      await penyimpanToken.hapusSemua();
    } catch (_) {
      // Storage benar-benar tidak dapat dipakai; cukup kosongkan memori.
    }
    _kosongkanMemori();
  }
}

/// Menyimpan sesi setelah login: tulis ke storage lalu set [pengguna].
///
/// Sesi lama dihapus lebih dulu agar tidak ada sisa token akun sebelumnya.
Future<void> simpanSesi(String token, Pengguna p, {String? refresh}) async {
  await penyimpanToken.hapusSemua();
  await penyimpanToken.tulis(kunciAccessToken, token);
  if (refresh != null) await penyimpanToken.tulis(kunciRefreshToken, refresh);
  await penyimpanToken.tulis(kunciProfil, jsonEncode(p.toJson()));
  accessToken = token;
  refreshToken = refresh;
  pengguna.value = p;
}

/// Tugas: menyimpan pasangan token baru hasil refresh. Profil tidak berubah.
///
/// Memori diperbarui lebih dulu: bila menulis ke storage gagal, request yang
/// sedang menunggu tetap dapat diulang dengan token baru.
Future<void> simpanToken(String access, String refresh) async {
  accessToken = access;
  refreshToken = refresh;
  await penyimpanToken.tulis(kunciAccessToken, access);
  await penyimpanToken.tulis(kunciRefreshToken, refresh);
}

/// Keluar: hapus semua lalu `pengguna.value = null`.
///
/// Memori tetap dikosongkan walaupun storage gagal dihapus, sehingga
/// aplikasi pasti kembali ke halaman Login.
Future<void> hapusSesi() async {
  try {
    await penyimpanToken.hapusSemua();
  } finally {
    _kosongkanMemori();
  }
}

void _kosongkanMemori() {
  accessToken = null;
  refreshToken = null;
  pengguna.value = null;
}
