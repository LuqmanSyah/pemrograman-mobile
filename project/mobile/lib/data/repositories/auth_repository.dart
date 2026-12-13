import 'package:flutter/foundation.dart';

import '../models/pengguna.dart';
import '../services/api_exception.dart';
import '../services/auth_service.dart';
import '../services/sesi_store.dart';

/// Satu-satunya pintu ViewModel ke data akun dan sesi (NFR-12).
///
/// Memberi tahu pendengar setiap kali pengguna berganti, termasuk saat sesi
/// dihapus otomatis oleh [ApiClient] (refresh ditolak atau akun nonaktif).
class AuthRepository extends ChangeNotifier {
  AuthRepository({required this._service, required this._sesi}) {
    _sesi.addListener(notifyListeners);
  }

  final AuthService _service;
  final SesiStore _sesi;

  /// Pengguna yang sedang login; null berarti belum login.
  Pengguna? get pengguna => _sesi.pengguna;

  /// Dipanggil sekali saat aplikasi dibuka.
  Future<void> pulihkanSesi() => _sesi.muat();

  /// Login, membaca profil, lalu menyimpan sesi.
  Future<Pengguna> masuk(String email, String password) async {
    final token = await _service.login(email.trim().toLowerCase(), password);
    final p = await _service.profil(token: token.access);
    await _sesi.simpan(
      access: token.access,
      refresh: token.refresh,
      pengguna: p,
    );
    return p;
  }

  /// Membaca ulang profil dari server setelah sesi dipulihkan, agar perubahan
  /// nama atau peran dari panel terbawa. Galat jaringan diabaikan: profil
  /// tersimpan tetap dipakai, sedangkan token yang ditolak sudah membuat
  /// [ApiClient] menghapus sesi.
  Future<void> segarkanProfil() async {
    if (_sesi.pengguna == null) return;
    try {
      await _sesi.perbaruiProfil(await _service.profil());
    } on ApiException {
      // 401/403 sudah ditangani ApiClient.
    } catch (_) {
      // Offline atau timeout: tetap memakai profil tersimpan.
    }
  }

  Future<void> keluar() => _sesi.hapus();

  @override
  void dispose() {
    _sesi.removeListener(notifyListeners);
    super.dispose();
  }
}
