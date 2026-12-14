import 'package:flutter/foundation.dart';

import '../../../data/models/prediksi.dart';
import '../../../data/models/produk.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../../data/repositories/produk_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';

enum UrutanStok {
  terkecil('Stok terkecil'),
  terbanyak('Stok terbanyak'),
  nama('Nama A–Z');

  const UrutanStok(this.label);
  final String label;
}

/// State layar Stok (wireframe M09 dan P04, US-19).
///
/// Untuk pemilik, [prediksi] diisi sehingga produk yang berisiko habis
/// sebelum tutup ikut ditandai (US-19 KP 2, US-22). Daftar risiko dimuat
/// bersamaan dengan stok; bila hanya risiko yang gagal, stok tetap tampil.
class StokViewModel extends ChangeNotifier {
  StokViewModel(
    this._repo,
    this._transaksi, {
    this._prediksi,
    DateTime Function()? sekarang,
  }) : _sekarang = sekarang ?? DateTime.now {
    _transaksi.addListener(muat);
  }

  final ProdukRepository _repo;
  final TransaksiRepository _transaksi;
  final PrediksiRepository? _prediksi;
  final DateTime Function() _sekarang;

  Map<int, RisikoHabis> _risiko = const {};

  List<StokProduk> _semua = [];
  UrutanStok _urutan = UrutanStok.terkecil;
  String _cari = '';
  DateTime? _diperbarui;
  bool _sedangMemuat = false;
  String? _galat;
  Future<void>? _muatBerjalan;
  bool _dibuang = false;

  UrutanStok get urutan => _urutan;
  String get kataCari => _cari;
  bool get sedangMemuat => _sedangMemuat;
  String? get galat => _galat;
  bool get sudahDimuat => _diperbarui != null;

  /// Waktu data terakhir berhasil dimuat ("Diperbarui 09.41").
  DateTime? get diperbarui => _diperbarui;

  List<StokProduk> get daftar {
    final cari = _cari.trim().toLowerCase();
    final hasil = _semua
        .where((p) => cari.isEmpty || p.nama.toLowerCase().contains(cari))
        .toList();
    int nama(StokProduk a, StokProduk b) =>
        a.nama.toLowerCase().compareTo(b.nama.toLowerCase());
    hasil.sort(switch (_urutan) {
      UrutanStok.terkecil => (a, b) {
        final s = a.stok.compareTo(b.stok);
        return s != 0 ? s : nama(a, b);
      },
      UrutanStok.terbanyak => (a, b) {
        final s = b.stok.compareTo(a.stok);
        return s != 0 ? s : nama(a, b);
      },
      UrutanStok.nama => nama,
    });
    return hasil;
  }

  int get jumlahHabis => _semua.where((p) => p.stok <= 0).length;

  /// True untuk pemilik: layar menampilkan tanda berisiko habis.
  bool get tampilkanRisiko => _prediksi != null;

  /// Risiko habis produk [id], atau null bila tidak berisiko.
  RisikoHabis? risiko(int id) => _risiko[id];

  /// Jumlah produk berisiko habis yang masih punya stok ("2 produk ...").
  int get jumlahBerisiko => _risiko.length;

  Future<void> muat() =>
      _muatBerjalan ??= _muat().whenComplete(() => _muatBerjalan = null);

  Future<void> _muat() async {
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      final risiko = _muatRisiko();
      _semua = await _repo.stok();
      _risiko = await risiko;
      _diperbarui = _sekarang();
    } catch (e) {
      _galat = pesanGalat(e);
    } finally {
      _sedangMemuat = false;
      _beriTahu();
    }
  }

  /// Galat daftar risiko tidak menggagalkan layar Stok: tanda risiko saja
  /// yang tidak tampil (stok tetap informasi utama layar ini).
  Future<Map<int, RisikoHabis>> _muatRisiko() async {
    final p = _prediksi;
    if (p == null) return const {};
    try {
      return await p.berisikoHabis();
    } catch (_) {
      return const {};
    }
  }

  void cari(String kata) {
    if (kata == _cari) return;
    _cari = kata;
    _beriTahu();
  }

  void aturUrutan(UrutanStok u) {
    if (u == _urutan) return;
    _urutan = u;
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
