import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:pos/ui/kasir/viewmodel/katalog_viewmodel.dart';
import 'package:pos/ui/kasir/viewmodel/keranjang_viewmodel.dart';

import '../helpers.dart';

void main() {
  late Tumpukan t;
  late KeranjangViewModel keranjang;
  late KatalogViewModel vm;

  setUp(() async {
    t = Tumpukan();
    await t.masuk();
    keranjang = KeranjangViewModel();
    vm = KatalogViewModel(t.produk, t.transaksi, keranjang);
  });

  tearDown(() => vm.dispose());

  test('memuat produk; chip hanya untuk kategori yang punya produk', () async {
    expect(vm.sudahDimuat, isFalse);
    await vm.muat();

    expect(vm.produk.map((p) => p.nama), [
      'Baguette Tradisional',
      'Croissant',
      'Pain au Chocolat',
      'Banette',
    ]);
    expect(vm.kategori.map((k) => k.nama), ['Roti', 'Pastri']);
    expect(vm.produk.last.habis, isTrue);
  });

  test('produk berstok tampil lebih dulu, produk habis di bawah', () async {
    t.server.produk[1]['stok'] = 0; // Croissant habis
    await vm.muat();

    // Di dalam kedua kelompok, urutan server dipertahankan.
    expect(vm.produk.map((p) => p.nama), [
      'Baguette Tradisional',
      'Pain au Chocolat',
      'Croissant',
      'Banette',
    ]);

    // Urutan yang sama berlaku setelah filter kategori.
    vm.pilihKategori(2);
    expect(vm.produk.map((p) => p.nama), ['Pain au Chocolat', 'Croissant']);
  });

  test(
    'cari tanpa membedakan huruf dan filter kategori (US-06 KP 2)',
    () async {
      await vm.muat();
      final requestAwal = t.server.log.length;

      vm.cari('CHOC');
      expect(vm.produk.map((p) => p.nama), ['Pain au Chocolat']);
      vm.cari('');
      vm.pilihKategori(1);
      expect(vm.produk.map((p) => p.nama), ['Baguette Tradisional', 'Banette']);
      vm.cari('ban');
      expect(vm.produk.map((p) => p.nama), ['Banette']);
      // Tanpa request tambahan.
      expect(t.server.log.length, requestAwal);
    },
  );

  test(
    'UAT-02: harga baru tampil dan produk nonaktif hilang setelah muat ulang',
    () async {
      await vm.muat();
      keranjang.tambah(vm.produk[1]); // Croissant
      t.server.produk[1]['harga'] = 16500;
      t.server.produk.removeWhere((p) => p['nama'] == 'Pain au Chocolat');

      await vm.muat();

      expect(vm.produk.map((p) => p.nama), isNot(contains('Pain au Chocolat')));
      expect(vm.produk[1].harga, 16500);
      // Keranjang ikut memakai harga baru.
      expect(keranjang.total, 16500);
    },
  );

  test('filter kategori yang hilang dikembalikan ke Semua', () async {
    await vm.muat();
    vm.pilihKategori(2);
    t.server.produk.removeWhere((p) => p['kategori_id'] == 2);
    await vm.muat();
    expect(vm.kategoriId, isNull);
  });

  test('transaksi berhasil memicu muat ulang stok', () async {
    await vm.muat();
    await t.transaksi.bayarTunai(
      kunci: 'kunci-uji-01',
      item: {2: 4},
      uangDiterima: 60000,
    );
    await Future<void>.delayed(Duration.zero);
    await vm.muat();
    expect(vm.produk.firstWhere((p) => p.id == 2).stok, 20);
  });

  test('galat jaringan disimpan sebagai pesan', () async {
    final offline = Tumpukan(klien: _Offline());
    final vmOffline = KatalogViewModel(
      offline.produk,
      offline.transaksi,
      keranjang,
    );
    await vmOffline.muat();
    expect(
      vmOffline.galat,
      'Tidak dapat terhubung ke server. Periksa koneksi internet.',
    );
    expect(vmOffline.sudahDimuat, isFalse);
  });
}

class _Offline extends http.BaseClient {
  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) =>
      throw http.ClientException('Connection refused', request.url);
}
