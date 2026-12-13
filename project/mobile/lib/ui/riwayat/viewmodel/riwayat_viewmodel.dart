import 'package:flutter/foundation.dart';

import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';

/// State layar Riwayat transaksi (wireframe M08 dan P05, US-10).
///
/// Kasir hanya mendapat transaksinya sendiri (dibatasi server). Pemilik
/// mendapat semua dan dapat menyaring per kasir; pilihan kasirnya diambil
/// dari transaksi tanggal itu.
class RiwayatViewModel extends ChangeNotifier {
  RiwayatViewModel(
    this._repo, {
    required this.pemilik,
    DateTime Function()? sekarang,
  }) : _sekarang = sekarang ?? DateTime.now {
    _tanggal = _hari(_sekarang());
    _repo.addListener(_transaksiBaru);
  }

  final TransaksiRepository _repo;
  final DateTime Function() _sekarang;

  /// Menampilkan filter kasir dan nama kasir di setiap baris.
  final bool pemilik;

  late DateTime _tanggal;
  int? _kasirId;
  List<TransaksiRingkas> _daftar = [];
  List<KasirRingkas> _pilihanKasir = [];
  bool _sudahDimuat = false;
  bool _sedangMemuat = false;
  String? _galat;
  int _nomorMuat = 0;
  bool _dibuang = false;

  static DateTime _hari(DateTime w) => DateTime(w.year, w.month, w.day);

  DateTime get tanggal => _tanggal;
  DateTime get hariIni => _hari(_sekarang());
  int? get kasirId => _kasirId;
  List<TransaksiRingkas> get daftar => _daftar;
  List<KasirRingkas> get pilihanKasir => _pilihanKasir;
  bool get sudahDimuat => _sudahDimuat;
  bool get sedangMemuat => _sedangMemuat;
  String? get galat => _galat;

  int get jumlahLunas =>
      _daftar.where((t) => t.status == StatusTransaksi.lunas).length;

  /// Omzet hanya dari transaksi lunas.
  int get totalLunas => _daftar
      .where((t) => t.status == StatusTransaksi.lunas)
      .fold(0, (n, t) => n + t.total);

  Future<void> muat() async {
    // Nomor muat: hasil pemuatan lama (tanggal sebelumnya) dibuang.
    final nomor = ++_nomorMuat;
    _sedangMemuat = true;
    _galat = null;
    _beriTahu();
    try {
      final hasil = await _repo.riwayat(_tanggal, kasirId: _kasirId);
      if (nomor != _nomorMuat) return;
      _daftar = hasil;
      _sudahDimuat = true;
      if (_kasirId == null) {
        final kasir = <int, KasirRingkas>{
          for (final t in hasil) t.kasir.id: t.kasir,
        };
        _pilihanKasir = kasir.values.toList()
          ..sort((a, b) => a.nama.compareTo(b.nama));
      }
    } catch (e) {
      if (nomor != _nomorMuat) return;
      _galat = pesanGalat(e);
    } finally {
      if (nomor == _nomorMuat) {
        _sedangMemuat = false;
        _beriTahu();
      }
    }
  }

  /// Tanggal lain (US-10 KP 2). Filter kasir dikembalikan ke semua.
  Future<void> pilihTanggal(DateTime tanggal) {
    _tanggal = _hari(tanggal);
    _kasirId = null;
    _pilihanKasir = [];
    return muat();
  }

  /// null berarti semua kasir. Hanya untuk pemilik.
  Future<void> pilihKasir(int? id) {
    _kasirId = id;
    return muat();
  }

  void _transaksiBaru() {
    if (_tanggal == hariIni) muat();
  }

  void _beriTahu() {
    if (!_dibuang) notifyListeners();
  }

  @override
  void dispose() {
    _dibuang = true;
    _repo.removeListener(_transaksiBaru);
    super.dispose();
  }
}
