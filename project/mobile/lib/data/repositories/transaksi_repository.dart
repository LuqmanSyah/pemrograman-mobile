import 'package:flutter/foundation.dart';

import '../models/transaksi.dart';
import '../services/api_exception.dart';
import '../services/transaksi_service.dart';

/// Satu-satunya pintu ViewModel ke data transaksi (NFR-12).
///
/// Memberi tahu pendengar setiap kali stok di server berubah karena kasir ini:
/// transaksi berhasil, atau ditolak karena stok yang terlihat sudah usang.
/// Katalog, Stok, dan Riwayat mendengarkan ini untuk memuat ulang datanya.
class TransaksiRepository extends ChangeNotifier {
  TransaksiRepository(this._service);

  final TransaksiService _service;

  Future<Struk> bayarTunai({
    required String kunci,
    required Map<int, int> item,
    required int uangDiterima,
  }) async {
    try {
      final struk = await _service.buatTunai(
        kunci: kunci,
        item: item,
        uangDiterima: uangDiterima,
      );
      notifyListeners();
      return struk;
    } on StokKurangException {
      notifyListeners();
      rethrow;
    }
  }

  Future<List<TransaksiRingkas>> riwayat(DateTime tanggal, {int? kasirId}) =>
      _service.riwayat(tanggal, kasirId: kasirId);

  Future<Struk> detail(int id) => _service.detail(id);
}
