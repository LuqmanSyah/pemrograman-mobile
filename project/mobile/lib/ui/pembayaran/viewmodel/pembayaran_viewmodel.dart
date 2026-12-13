import 'package:flutter/foundation.dart';

import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../../data/services/api_exception.dart';
import '../../kasir/viewmodel/keranjang_viewmodel.dart';

/// Pesan bila balasan server tidak diterima. Transaksi mungkin sudah tersimpan,
/// tetapi aman dikirim ulang karena kuncinya sama (US-08 KP 5 dan KP 6).
const pesanHasilTidakPasti =
    'Koneksi terputus sebelum server membalas, jadi transaksi mungkin sudah '
    'tersimpan. Tekan Coba lagi: transaksi yang sama tidak akan tercatat dua kali.';

/// State layar Pembayaran tunai (wireframe M04, US-08).
class PembayaranViewModel extends ChangeNotifier {
  PembayaranViewModel(this._transaksi, this._keranjang) {
    _keranjang.addListener(_beriTahu);
  }

  final TransaksiRepository _transaksi;
  final KeranjangViewModel _keranjang;

  int _uang = 0;
  bool _sedangMengirim = false;
  String? _galat;
  List<ProdukKurang> _kekurangan = const [];
  bool _hasilTidakPasti = false;
  bool _dibuang = false;

  int get total => _keranjang.total;
  int get jumlahUnit => _keranjang.jumlahUnit;
  int get uangDiterima => _uang;

  /// Negatif berarti uang kurang.
  int get kembalian => _uang - total;
  bool get uangCukup => total > 0 && _uang >= total;

  /// Tombol cepat (US-08 KP 1). Uang pas selalu pertama.
  List<int> get tombolCepat => [total, 20000, 50000, 100000];

  bool get sedangMengirim => _sedangMengirim;
  String? get galat => _galat;

  /// Produk yang stoknya kurang menurut balasan 409 terakhir.
  List<ProdukKurang> get kekurangan => _kekurangan;

  /// Percobaan terakhir putus sebelum ada balasan; tombol menjadi "Coba lagi".
  bool get hasilTidakPasti => _hasilTidakPasti;

  /// Tombol Selesaikan aktif hanya bila uang cukup (US-08 KP 2), keranjang
  /// tidak bermasalah, dan tidak ada request yang sedang berjalan (KP 5).
  bool get bisaSelesaikan =>
      uangCukup && _keranjang.bisaBayar && !_sedangMengirim;

  void aturUang(int nilai) {
    if (nilai == _uang) return;
    _uang = nilai;
    _beriTahu();
  }

  /// Mengirim transaksi. Mengembalikan struk bila berhasil; keranjang lalu
  /// dikosongkan. Bila gagal, keranjang tetap utuh dan [galat] terisi.
  Future<Struk?> selesaikan() async {
    if (!bisaSelesaikan) return null;
    _sedangMengirim = true;
    _galat = null;
    _kekurangan = const [];
    _beriTahu();
    try {
      final struk = await _transaksi.bayarTunai(
        kunci: _keranjang.kunciIdempoten,
        item: _keranjang.isi,
        uangDiterima: _uang,
      );
      _hasilTidakPasti = false;
      _keranjang.kosongkan();
      return struk;
    } on StokKurangException catch (e) {
      _hasilTidakPasti = false;
      _galat = e.pesan;
      _kekurangan = e.produk;
      _keranjang.terapkanKekurangan(e.produk);
      return null;
    } catch (e) {
      _hasilTidakPasti = galatJaringan(e);
      _galat = _hasilTidakPasti ? pesanHasilTidakPasti : pesanGalat(e);
      return null;
    } finally {
      _sedangMengirim = false;
      _beriTahu();
    }
  }

  void _beriTahu() {
    if (!_dibuang) notifyListeners();
  }

  @override
  void dispose() {
    _dibuang = true;
    _keranjang.removeListener(_beriTahu);
    super.dispose();
  }
}
