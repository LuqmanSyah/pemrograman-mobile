import 'package:flutter/foundation.dart';

import '../../../data/models/prediksi.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../../data/services/api_exception.dart';

enum TabPrediksi { rekomendasi, tujuhHari }

enum HariRekomendasi { hariIni, besok }

/// State layar Prediksi (wireframe P02, US-20, US-21): rekomendasi produksi
/// hari ini atau besok, dan prediksi 7 hari semua produk.
class PrediksiViewModel extends ChangeNotifier {
  PrediksiViewModel(this._repo, {DateTime Function()? sekarang})
    : _sekarang = sekarang ?? DateTime.now;

  final PrediksiRepository _repo;
  final DateTime Function() _sekarang;

  TabPrediksi _tab = TabPrediksi.rekomendasi;
  HariRekomendasi _hari = HariRekomendasi.besok;
  final _rekomendasi = <HariRekomendasi, DaftarRekomendasi>{};
  List<PrediksiProduk>? _tujuhHari;
  bool _sedangMemuat = false;
  String? _galat;
  bool _dibuang = false;

  TabPrediksi get tab => _tab;
  HariRekomendasi get hari => _hari;
  bool get sedangMemuat => _sedangMemuat;
  String? get galat => _galat;

  DateTime get hariIni {
    final s = _sekarang();
    return DateTime(s.year, s.month, s.day);
  }

  DateTime tanggal(HariRekomendasi h) => h == HariRekomendasi.hariIni
      ? hariIni
      : hariIni.add(const Duration(days: 1));

  /// Rekomendasi untuk [hari] yang dipilih, atau null bila belum dimuat.
  DaftarRekomendasi? get rekomendasi => _rekomendasi[_hari];

  /// Produk tanpa riwayat tetap bisa dibuka meskipun prediksinya nol.
  List<PrediksiProduk>? get tujuhHari => _tujuhHari;

  bool get sudahDimuat => switch (_tab) {
    TabPrediksi.rekomendasi => rekomendasi != null,
    TabPrediksi.tujuhHari => _tujuhHari != null,
  };

  /// Memuat ulang isi tab yang sedang tampil.
  Future<void> muat() async {
    final tab = _tab;
    final hari = _hari;
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      switch (tab) {
        case TabPrediksi.rekomendasi:
          _rekomendasi[hari] = await _repo.rekomendasi(tanggal(hari));
        case TabPrediksi.tujuhHari:
          _tujuhHari = await _repo.daftarPrediksi();
      }
    } catch (e) {
      _galat = pesanGalat(e);
    } finally {
      _sedangMemuat = false;
      _beriTahu();
    }
  }

  void pilihTab(TabPrediksi t) {
    if (t == _tab) return;
    _tab = t;
    _galat = null;
    _beriTahu();
    if (!sudahDimuat) muat();
  }

  void pilihHari(HariRekomendasi h) {
    if (h == _hari) return;
    _hari = h;
    _galat = null;
    _beriTahu();
    if (rekomendasi == null) muat();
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

/// State detail prediksi satu produk (wireframe P03).
class DetailPrediksiViewModel extends ChangeNotifier {
  DetailPrediksiViewModel(this._repo, this.produkId);

  final PrediksiRepository _repo;
  final int produkId;

  GrafikPrediksi? _grafik;
  String? _galat;
  bool _dibuang = false;

  GrafikPrediksi? get grafik => _grafik;
  String? get galat => _galat;

  Future<void> muat() async {
    _galat = null;
    _beriTahu();
    try {
      _grafik = await _repo.grafik(produkId);
    } catch (e) {
      _galat = pesanGalat(e);
    }
    _beriTahu();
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
