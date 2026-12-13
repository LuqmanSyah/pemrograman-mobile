import 'package:flutter/foundation.dart';

import '../../../data/models/pengguna.dart';
import '../../../data/repositories/auth_repository.dart';

/// State dan logika layar Profil (wireframe M10).
class ProfilViewModel extends ChangeNotifier {
  ProfilViewModel(this._auth);

  final AuthRepository _auth;

  bool _sedangKeluar = false;

  bool get sedangKeluar => _sedangKeluar;

  Pengguna? get pengguna => _auth.pengguna;

  /// Menghapus sesi; aplikasi kembali ke Login karena mendengarkan
  /// [AuthRepository].
  Future<void> keluar() async {
    if (_sedangKeluar) return;
    _sedangKeluar = true;
    notifyListeners();
    await _auth.keluar();
  }
}
