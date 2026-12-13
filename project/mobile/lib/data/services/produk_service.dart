import 'dart:convert';

import '../../core/config/api_config.dart';
import '../models/produk.dart';
import 'api_client.dart';
import 'api_exception.dart';

/// Pembungkus `GET /kategori`, `GET /produk`, dan `GET /stok`.
class ProdukService {
  ProdukService(this._client);

  final ApiClient _client;

  Future<List<Map<String, dynamic>>> _daftar(String path) async {
    final res = cekRespons(
      await _client.get(_client.uri(path)).timeout(batasWaktu),
    );
    return (jsonDecode(res.body) as List).cast<Map<String, dynamic>>();
  }

  Future<List<Kategori>> kategori() async =>
      (await _daftar('/kategori')).map(Kategori.fromJson).toList();

  /// Seluruh katalog sekaligus (sampai 300 produk, NFR-02). Pencarian dan
  /// filter kategori dilakukan di aplikasi agar tidak ada request per huruf.
  Future<List<Produk>> produk() async =>
      (await _daftar('/produk')).map(Produk.fromJson).toList();

  Future<List<StokProduk>> stok() async =>
      (await _daftar('/stok')).map(StokProduk.fromJson).toList();
}
