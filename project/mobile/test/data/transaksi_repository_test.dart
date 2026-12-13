import 'package:flutter_test/flutter_test.dart';
import 'package:pos/data/models/transaksi.dart';
import 'package:pos/data/services/api_exception.dart';

import '../helpers.dart';

void main() {
  late Tumpukan t;
  var diberiTahu = 0;

  setUp(() async {
    t = Tumpukan();
    await t.masuk();
    diberiTahu = 0;
    t.transaksi.addListener(() => diberiTahu++);
  });

  test('bayar tunai mengirim kunci idempoten dan membaca struk', () async {
    final struk = await t.transaksi.bayarTunai(
      kunci: 'kunci-uji-0001',
      item: {2: 2, 1: 1},
      uangDiterima: 100000,
    );

    expect(t.server.kunciDiterima, ['kunci-uji-0001']);
    expect(struk.nomor, 'TRX-20261213-0041');
    expect(struk.kasir.nama, 'Rina Wulandari');
    expect(struk.metode, MetodeBayar.tunai);
    expect(struk.status, StatusTransaksi.lunas);
    expect(struk.item.map((i) => (i.nama, i.jumlah, i.subtotal)), [
      ('Croissant', 2, 30000),
      ('Baguette Tradisional', 1, 22000),
    ]);
    expect(struk.total, 52000);
    expect(struk.kembalian, 48000);
    expect(struk.jumlahUnit, 3);
    // Stok di layar sudah usang: pendengar diberi tahu.
    expect(diberiTahu, 1);
  });

  test('409 menjadi StokKurangException berisi produk dan sisa stok', () async {
    await expectLater(
      t.transaksi.bayarTunai(
        kunci: 'kunci-uji-0002',
        item: {3: 13, 4: 1},
        uangDiterima: 999999,
      ),
      throwsA(
        isA<StokKurangException>()
            .having((e) => e.kode, 'kode', 409)
            .having(
              (e) => e.pesan,
              'pesan',
              'Stok tidak cukup: Pain au Chocolat (tersisa 12), Banette (habis)',
            )
            .having(
              (e) => e.produk.map((p) => (p.produkId, p.stok, p.diminta)),
              'produk',
              [(3, 12, 13), (4, 0, 1)],
            ),
      ),
    );
    expect(diberiTahu, 1);
    expect(t.server.transaksi, isEmpty);
  });

  test('galat lain tidak memberi tahu pendengar', () async {
    await expectLater(
      t.transaksi.bayarTunai(
        kunci: 'kunci-uji-0003',
        item: {2: 1},
        uangDiterima: 1000,
      ),
      throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 400)),
    );
    expect(diberiTahu, 0);
  });

  test('riwayat mengirim tanggal dan kasir_id', () async {
    await t.transaksi.riwayat(DateTime(2026, 12, 5), kasirId: 7);
    expect(t.server.log.last, startsWith('GET /transaksi'));
    // Path di log tanpa query; periksa lewat respons kosong untuk tanggal lain.
    expect(await t.transaksi.riwayat(DateTime(2026, 12, 5)), isEmpty);
  });

  test('detail transaksi kasir lain 404', () async {
    await expectLater(
      t.transaksi.detail(999),
      throwsA(
        isA<ApiException>().having(
          (e) => e.pesan,
          'pesan',
          'Transaksi tidak ditemukan',
        ),
      ),
    );
  });
}
