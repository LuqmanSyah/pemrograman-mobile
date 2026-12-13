import '../models/produk.dart';
import '../services/produk_service.dart';

/// Satu-satunya pintu ViewModel ke data katalog dan stok (NFR-12).
class ProdukRepository {
  ProdukRepository(this._service);

  final ProdukService _service;

  /// Kategori dan produk dimuat bersamaan untuk layar Kasir. `Future.wait`
  /// meneruskan galat pertama apa adanya (bukan dibungkus), sehingga
  /// `pesanGalat()` tetap mengenali galat jaringan.
  Future<({List<Kategori> kategori, List<Produk> produk})> katalog() async {
    final hasil = await Future.wait<Object>([
      _service.kategori(),
      _service.produk(),
    ]);
    return (
      kategori: hasil[0] as List<Kategori>,
      produk: hasil[1] as List<Produk>,
    );
  }

  Future<List<StokProduk>> stok() => _service.stok();
}
