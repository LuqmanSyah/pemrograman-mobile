import 'package:flutter/foundation.dart';

import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';

/// State layar Struk (wireframe M07, US-09, US-10 KP 4).
///
/// Struk dari pembayaran sudah ada di tangan; struk dari Riwayat dimuat dari
/// `GET /transaksi/{id}`.
class StrukViewModel extends ChangeNotifier {
  StrukViewModel(this._repo, {required this.transaksiId, this._struk});

  final TransaksiRepository _repo;
  final int transaksiId;

  Struk? _struk;
  bool _sedangMemuat = false;
  String? _galat;
  bool _dibuang = false;

  Struk? get struk => _struk;
  bool get sedangMemuat => _sedangMemuat;
  String? get galat => _galat;

  Future<void> muat() async {
    if (_sedangMemuat) return;
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      _struk = await _repo.detail(transaksiId);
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
    super.dispose();
  }
}
