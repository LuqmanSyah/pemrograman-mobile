import 'package:flutter/foundation.dart';

import '../../../data/repositories/auth_repository.dart';
import '../../../data/services/api_exception.dart';

/// State dan logika layar Login (US-01).
///
/// Setelah login berhasil, ViewModel tidak berpindah layar sendiri: aplikasi
/// mendengarkan [AuthRepository] dan menampilkan layar awal sesuai peran.
class LoginViewModel extends ChangeNotifier {
  LoginViewModel(this._auth);

  final AuthRepository _auth;

  bool _sedangMemuat = false;
  String? _galat;
  bool _dibuang = false;

  /// True selama request login berjalan; tombol Masuk dinonaktifkan.
  bool get sedangMemuat => _sedangMemuat;

  /// Pesan galat dari server atau jaringan, misalnya "Email atau password salah".
  String? get galat => _galat;

  /// Mengembalikan true bila login berhasil. Panggilan saat request sebelumnya
  /// belum selesai diabaikan, sehingga tombol tidak terkirim dua kali.
  Future<bool> masuk(String email, String password) async {
    if (_sedangMemuat) return false;
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      await _auth.masuk(email, password);
      return true;
    } catch (e) {
      _galat = pesanGalat(e);
      return false;
    } finally {
      _sedangMemuat = false;
      _beriTahu();
    }
  }

  /// Menghapus pesan galat saat pengguna mulai mengetik ulang.
  void hapusGalat() {
    if (_galat == null) return;
    _galat = null;
    _beriTahu();
  }

  // Login berhasil membuat layar Login dilepas, sehingga ViewModel bisa
  // sudah dibuang ketika blok finally berjalan.
  void _beriTahu() {
    if (!_dibuang) notifyListeners();
  }

  @override
  void dispose() {
    _dibuang = true;
    super.dispose();
  }
}
