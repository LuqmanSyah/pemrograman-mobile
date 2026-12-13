import 'package:flutter/foundation.dart';

import '../../../core/utils/uuid.dart';
import '../../../data/models/produk.dart';
import '../../../data/models/transaksi.dart';

/// Satu baris keranjang. [produk] adalah salinan terakhir dari katalog,
/// sehingga harga dan batas stok ikut berubah saat katalog dimuat ulang.
class ItemKeranjang {
  const ItemKeranjang(this.produk, this.jumlah, {this.dijual = true});

  final Produk produk;
  final int jumlah;

  /// False bila produk sudah tidak ada di katalog (dinonaktifkan admin).
  final bool dijual;

  int get subtotal => produk.harga * jumlah;

  /// Jumlah melebihi stok terbaru atau produk tidak dijual lagi: keranjang
  /// harus diperbaiki sebelum dibayar.
  bool get bermasalah => !dijual || jumlah > produk.stok;

  ItemKeranjang _ubah({Produk? produk, int? jumlah, bool? dijual}) =>
      ItemKeranjang(
        produk ?? this.produk,
        jumlah ?? this.jumlah,
        dijual: dijual ?? this.dijual,
      );
}

/// Keranjang yang sedang disusun (US-07).
///
/// Dibuat di `ShellView`, bukan di layar Kasir, agar isinya tetap ada saat
/// kasir berpindah tab (US-07 KP 6) dan setelah pembayaran gagal (US-08 KP 6).
///
/// Kunci idempoten melekat pada isi keranjang: dibuat saat pertama kali
/// dibayar, dipakai ulang untuk setiap percobaan ulang selama isinya sama,
/// dan dibuang begitu isi keranjang berubah atau transaksi berhasil.
class KeranjangViewModel extends ChangeNotifier {
  KeranjangViewModel({String Function()? buatKunci})
    : _buatKunci = buatKunci ?? uuidV4;

  final String Function() _buatKunci;

  // Map Dart menjaga urutan sisip: item tampil sesuai urutan dipilih.
  final _item = <int, ItemKeranjang>{};
  String? _kunci;

  List<ItemKeranjang> get item => List.unmodifiable(_item.values);
  bool get kosong => _item.isEmpty;
  int get jumlahUnit => _item.values.fold(0, (n, i) => n + i.jumlah);
  int get total => _item.values.fold(0, (n, i) => n + i.subtotal);
  bool get adaMasalah => _item.values.any((i) => i.bermasalah);
  bool get bisaBayar => !kosong && !adaMasalah;

  /// produk_id -> jumlah, untuk dikirim ke server.
  Map<int, int> get isi => {
    for (final i in _item.values) i.produk.id: i.jumlah,
  };

  /// Jumlah [produkId] di keranjang (badge di kartu katalog).
  int jumlahDi(int produkId) => _item[produkId]?.jumlah ?? 0;

  /// `Idempotency-Key` untuk percobaan bayar isi keranjang saat ini.
  String get kunciIdempoten => _kunci ??= _buatKunci();

  void _isiBerubah() {
    _kunci = null;
    notifyListeners();
  }

  /// Ketukan di katalog menambah 1 (US-07 KP 1). Mengembalikan false bila
  /// jumlah sudah sama dengan stok (KP 3) atau produk habis.
  bool tambah(Produk produk) {
    final sekarang = jumlahDi(produk.id);
    if (sekarang + 1 > produk.stok) return false;
    _item[produk.id] = ItemKeranjang(produk, sekarang + 1);
    _isiBerubah();
    return true;
  }

  /// Tombol kurang; jumlah 1 dikurangi berarti item dihapus.
  void kurangi(int produkId) {
    final i = _item[produkId];
    if (i == null) return;
    if (i.jumlah <= 1) {
      _item.remove(produkId);
    } else {
      _item[produkId] = i._ubah(jumlah: i.jumlah - 1);
    }
    _isiBerubah();
  }

  /// Jumlah yang diketik langsung (US-07 KP 2). 0 menghapus item. Mengembalikan
  /// pesan galat bila jumlah tidak boleh, atau null bila berhasil.
  String? aturJumlah(int produkId, int jumlah) {
    final i = _item[produkId];
    if (i == null) return null;
    if (jumlah < 0) return 'Jumlah tidak boleh negatif';
    if (jumlah > i.produk.stok) {
      return 'Stok ${i.produk.nama} tinggal ${i.produk.stok}';
    }
    if (jumlah == i.jumlah) return null;
    if (jumlah == 0) {
      _item.remove(produkId);
    } else {
      _item[produkId] = i._ubah(jumlah: jumlah);
    }
    _isiBerubah();
    return null;
  }

  void hapus(int produkId) {
    if (_item.remove(produkId) != null) _isiBerubah();
  }

  /// Dipanggil setelah konfirmasi (US-07 KP 5) dan setelah transaksi berhasil.
  void kosongkan() {
    if (_item.isEmpty && _kunci == null) return;
    _item.clear();
    _isiBerubah();
  }

  /// Menyalin harga dan stok terbaru dari katalog. Produk yang hilang dari
  /// katalog ditandai tidak dijual. Isi keranjang (produk dan jumlah) tidak
  /// berubah, jadi kunci idempoten tetap.
  void sinkronkan(List<Produk> katalog) {
    if (_item.isEmpty) return;
    final baru = {for (final p in katalog) p.id: p};
    for (final MapEntry(:key, :value) in _item.entries.toList()) {
      final p = baru[key];
      _item[key] = p == null
          ? value._ubah(dijual: false)
          : value._ubah(produk: p, dijual: true);
    }
    notifyListeners();
  }

  /// Stok terbaru dari balasan 409, langsung dipakai tanpa menunggu katalog
  /// dimuat ulang. Jumlah tidak diubah: kasir yang memutuskan.
  void terapkanKekurangan(List<ProdukKurang> kurang) {
    for (final k in kurang) {
      final i = _item[k.produkId];
      if (i == null) continue;
      _item[k.produkId] = i._ubah(produk: i.produk.copyWith(stok: k.stok));
    }
    notifyListeners();
  }
}
