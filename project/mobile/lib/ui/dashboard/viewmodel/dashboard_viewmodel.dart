import 'package:flutter/foundation.dart';

import '../../../data/models/prediksi.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';

/// State Dashboard pemilik (wireframe P01, P06, P07; US-28).
///
/// Data diambil dengan satu request GraphQL. Dimuat ulang saat layar
/// ditarik dan setelah ada transaksi baru dari perangkat ini.
class DashboardViewModel extends ChangeNotifier {
  DashboardViewModel(this._repo, this._transaksi) {
    _transaksi.addListener(muat);
  }

  final PrediksiRepository _repo;
  final TransaksiRepository _transaksi;

  Dashboard? _data;
  bool _sedangMemuat = false;
  String? _galat;
  Future<void>? _muatBerjalan;
  bool _dibuang = false;

  Dashboard? get data => _data;
  bool get sedangMemuat => _sedangMemuat;

  /// Galat pemuatan terakhir. Bila [data] sudah ada, data lama tetap tampil
  /// dan galat ditampilkan sebagai snackbar.
  String? get galat => _galat;

  Future<void> muat() =>
      _muatBerjalan ??= _muat().whenComplete(() => _muatBerjalan = null);

  Future<void> _muat() async {
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      _data = await _repo.dashboard();
    } catch (e) {
      _galat = pesanGalat(e);
    } finally {
      _sedangMemuat = false;
      _beriTahu();
    }
  }

  void _beriTahu() {
    if (!_dibuang) notifyListeners();
  }

  @override
  void dispose() {
    _dibuang = true;
    _transaksi.removeListener(muat);
    super.dispose();
  }
}
