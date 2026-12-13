import 'package:flutter_test/flutter_test.dart';
import 'package:pos/ui/riwayat/viewmodel/riwayat_viewmodel.dart';
import 'package:pos/ui/stok/viewmodel/stok_viewmodel.dart';

import '../helpers.dart';

void main() {
  final hariIni = DateTime(2026, 12, 13, 10);

  Future<Tumpukan> denganTransaksi() async {
    final t = Tumpukan();
    t.server.jam = () => hariIni;
    await t.masuk('rina@roti.test');
    await t.transaksi.bayarTunai(
      kunci: 'kunci-uji-1',
      item: {2: 1},
      uangDiterima: 20000,
    );
    await t.masuk('sari@roti.test');
    await t.transaksi.bayarTunai(
      kunci: 'kunci-uji-2',
      item: {1: 1},
      uangDiterima: 22000,
    );
    t.server.transaksi.first['status'] = 'gagal';
    return t;
  }

  group('Riwayat (US-10)', () {
    test('kasir hanya melihat transaksinya sendiri hari ini', () async {
      final t = await denganTransaksi();
      await t.masuk('rina@roti.test');
      final vm = RiwayatViewModel(
        t.transaksi,
        pemilik: false,
        sekarang: () => hariIni,
      );

      await vm.muat();

      expect(vm.tanggal, DateTime(2026, 12, 13));
      expect(vm.daftar.map((x) => x.kasir.nama), ['Rina Wulandari']);
    });

    test(
      'pemilik melihat semua, ringkasan lunas, dan bisa menyaring kasir',
      () async {
        final t = await denganTransaksi();
        final vm = RiwayatViewModel(
          t.transaksi,
          pemilik: true,
          sekarang: () => hariIni,
        );

        await vm.muat();
        expect(vm.daftar, hasLength(2));
        expect(vm.jumlahLunas, 1);
        expect(vm.totalLunas, 22000);
        expect(vm.pilihanKasir.map((k) => k.nama), [
          'Rina Wulandari',
          'Sari Pratiwi',
        ]);

        await vm.pilihKasir(1);
        expect(vm.daftar.map((x) => x.kasir.id), [1]);
        // Pilihan kasir tetap lengkap saat disaring.
        expect(vm.pilihanKasir, hasLength(2));

        await vm.pilihTanggal(DateTime(2026, 12, 12));
        expect(vm.kasirId, isNull);
        expect(vm.daftar, isEmpty);
      },
    );
  });

  group('Stok (US-19)', () {
    test('stok terkecil dulu, bisa diurutkan lain dan dicari', () async {
      final t = Tumpukan();
      await t.masuk();
      final vm = StokViewModel(t.produk, t.transaksi, sekarang: () => hariIni);

      await vm.muat();
      expect(vm.diperbarui, hariIni);
      expect(vm.daftar.map((p) => p.stok), [0, 12, 18, 24]);
      expect(vm.daftar.first.kategori, 'Roti');
      expect(vm.jumlahHabis, 1);

      vm.aturUrutan(UrutanStok.terbanyak);
      expect(vm.daftar.map((p) => p.stok), [24, 18, 12, 0]);
      vm.aturUrutan(UrutanStok.nama);
      expect(vm.daftar.first.nama, 'Baguette Tradisional');
      vm.cari('crois');
      expect(vm.daftar.map((p) => p.nama), ['Croissant']);
    });
  });
}
