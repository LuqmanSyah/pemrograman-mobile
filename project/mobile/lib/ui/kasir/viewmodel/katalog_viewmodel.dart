import 'package:flutter/foundation.dart';

import '../../../data/models/produk.dart';
import '../../../data/repositories/produk_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';
import 'keranjang_viewmodel.dart';

/// State layar Kasir (wireframe M02, US-06).
///
/// Katalog dimuat sekaligus, lalu pencarian dan filter kategori dilakukan di
/// sini tanpa request tambahan. Setiap katalog selesai dimuat, harga dan stok
/// di keranjang ikut diperbarui.
class KatalogViewModel extends ChangeNotifier {
  KatalogViewModel(this._repo, this._transaksi, this._keranjang) {
    // Transaksi berhasil atau ditolak karena stok: stok di layar sudah usang.
    _transaksi.addListener(muat);
  }

  final ProdukRepository _repo;
  final TransaksiRepository _transaksi;
  final KeranjangViewModel _keranjang;

  List<Kategori> _kategori = [];
  List<Produk> _semua = [];
  bool _sudahDimuat = false;
  bool _sedangMemuat = false;
  String? _galat;
  String _cari = '';
  int? _kategoriId;
  Future<void>? _muatBerjalan;
  bool _dibuang = false;

  bool get sedangMemuat => _sedangMemuat;
  String? get galat => _galat;
  bool get sudahDimuat => _sudahDimuat;
  String get kataCari => _cari;
  int? get kategoriId => _kategoriId;

  /// Kategori yang punya produk di katalog (chip filter).
  List<Kategori> get kategori {
    final dipakai = {for (final p in _semua) p.kategoriId};
    return _kategori.where((k) => dipakai.contains(k.id)).toList();
  }

  /// Produk setelah pencarian dan filter. Produk yang masih berstok tampil
  /// lebih dulu, lalu produk habis; di dalam kedua kelompok tetap terurut
  /// nama seperti dari server. Stok hanya berubah saat katalog dimuat ulang,
  /// jadi kartu tidak berpindah tempat selama kasir mengisi keranjang.
  List<Produk> get produk {
    final cari = _cari.trim().toLowerCase();
    final cocok = _semua
        .where((p) => _kategoriId == null || p.kategoriId == _kategoriId)
        .where((p) => cari.isEmpty || p.nama.toLowerCase().contains(cari));
    return [
      ...cocok.where((p) => !p.habis),
      ...cocok.where((p) => p.habis),
    ];
  }

  /// Memuat ulang katalog (layar dibuka, pull-to-refresh, Coba lagi).
  /// Panggilan saat pemuatan masih berjalan memakai pemuatan yang sama.
  Future<void> muat() =>
      _muatBerjalan ??= _muat().whenComplete(() => _muatBerjalan = null);

  Future<void> _muat() async {
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      final hasil = await _repo.katalog();
      _kategori = hasil.kategori;
      _semua = hasil.produk;
      _sudahDimuat = true;
      if (_kategoriId != null && !kategori.any((k) => k.id == _kategoriId)) {
        _kategoriId = null;
      }
      _keranjang.sinkronkan(_semua);
    } catch (e) {
      _galat = pesanGalat(e);
    } finally {
      _sedangMemuat = false;
      _beriTahu();
    }
  }

  void cari(String kata) {
    if (kata == _cari) return;
    _cari = kata;
    _beriTahu();
  }

  /// null berarti "Semua".
  void pilihKategori(int? id) {
    if (id == _kategoriId) return;
    _kategoriId = id;
    _beriTahu();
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
