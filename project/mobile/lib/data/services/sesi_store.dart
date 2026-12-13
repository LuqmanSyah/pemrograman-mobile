import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../models/pengguna.dart';
import 'token_storage.dart';

/// Sesi login: token di memori dan salinannya di penyimpanan aman.
///
/// Memberi tahu pendengar setiap kali pengguna berganti (login, keluar,
/// atau auto-logout dari [ApiClient]) sehingga aplikasi berpindah layar.
class SesiStore extends ChangeNotifier {
  SesiStore(this._storage);

  final TokenStorage _storage;

  static const kunciAccess = 'access_token';
  static const kunciRefresh = 'refresh_token';
  static const kunciProfil = 'profil';

  String? _accessToken;
  String? _refreshToken;
  Pengguna? _pengguna;

  String? get accessToken => _accessToken;
  String? get refreshToken => _refreshToken;

  /// Pengguna yang sedang login; null berarti belum login.
  Pengguna? get pengguna => _pengguna;

  /// Memulihkan sesi saat aplikasi dibuka (US-01 KP 4).
  ///
  /// Bila storage tidak dapat dibaca (misalnya kunci Keystore hilang setelah
  /// aplikasi dipulihkan dari backup) atau profil rusak, sesi dihapus sehingga
  /// aplikasi dibuka di layar Login, bukan crash.
  Future<void> muat() async {
    try {
      final access = await _storage.baca(kunciAccess);
      final refresh = await _storage.baca(kunciRefresh);
      final profil = await _storage.baca(kunciProfil);
      if (access == null || refresh == null || profil == null) return;
      final p = Pengguna.fromJson(jsonDecode(profil) as Map<String, dynamic>);
      _accessToken = access;
      _refreshToken = refresh;
      _ganti(p);
    } catch (_) {
      await hapus();
    }
  }

  /// Menyimpan sesi baru setelah login. Sisa sesi akun lama dihapus dulu.
  Future<void> simpan({
    required String access,
    required String refresh,
    required Pengguna pengguna,
  }) async {
    await _storage.hapusSemua();
    await _storage.tulis(kunciAccess, access);
    await _storage.tulis(kunciRefresh, refresh);
    await _storage.tulis(kunciProfil, jsonEncode(pengguna.toJson()));
    _accessToken = access;
    _refreshToken = refresh;
    _ganti(pengguna);
  }

  /// Pasangan token baru hasil refresh. Memori diperbarui lebih dulu: bila
  /// menulis ke storage gagal, request yang menunggu tetap memakai token baru.
  Future<void> perbaruiToken(String access, String refresh) async {
    _accessToken = access;
    _refreshToken = refresh;
    await _storage.tulis(kunciAccess, access);
    await _storage.tulis(kunciRefresh, refresh);
  }

  /// Profil terbaru dari server (misalnya nama atau peran diubah admin).
  Future<void> perbaruiProfil(Pengguna pengguna) async {
    if (_pengguna == null) return;
    await _storage.tulis(kunciProfil, jsonEncode(pengguna.toJson()));
    _ganti(pengguna);
  }

  /// Keluar. Memori tetap dikosongkan walaupun storage gagal dihapus, sehingga
  /// aplikasi pasti kembali ke layar Login.
  Future<void> hapus() async {
    try {
      await _storage.hapusSemua();
    } catch (_) {
      // Storage tidak dapat dipakai; cukup kosongkan memori.
    } finally {
      _accessToken = null;
      _refreshToken = null;
      _ganti(null);
    }
  }

  void _ganti(Pengguna? p) {
    if (p == _pengguna) return;
    _pengguna = p;
    notifyListeners();
  }
}
