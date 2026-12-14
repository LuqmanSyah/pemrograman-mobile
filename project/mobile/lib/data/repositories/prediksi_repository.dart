import '../models/prediksi.dart';
import '../services/prediksi_service.dart';

/// Satu-satunya pintu ViewModel ke data dashboard dan prediksi (NFR-12).
/// API hanya membaca tabel prediksi yang ditulis worker, jadi tidak ada
/// model yang dijalankan saat layar dibuka.
class PrediksiRepository {
  PrediksiRepository(this._service);

  final PrediksiService _service;

  Future<Dashboard> dashboard() => _service.dashboard();

  Future<DaftarRekomendasi> rekomendasi(DateTime tanggal) =>
      _service.rekomendasi(tanggal);

  Future<List<PrediksiProduk>> daftarPrediksi() => _service.daftarPrediksi();

  Future<GrafikPrediksi> grafik(int produkId) => _service.grafik(produkId);

  /// Produk berisiko habis, dipetakan menurut id produk (tanda di Stok).
  Future<Map<int, RisikoHabis>> berisikoHabis() async => {
    for (final r in await _service.berisikoHabis()) r.produkId: r,
  };
}
