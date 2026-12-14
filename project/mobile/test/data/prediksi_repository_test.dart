import 'package:flutter_test/flutter_test.dart';
import 'package:pos/data/models/prediksi.dart';
import 'package:pos/data/services/api_exception.dart';
import 'package:pos/data/services/graphql_client.dart';

import '../helpers.dart';

void main() {
  test('dashboard diambil dengan satu request GraphQL (US-28 KP 2)', () async {
    final t = Tumpukan();
    await t.masuk('sari@roti.test');
    t.server.log.clear();

    final d = await t.prediksi.dashboard();

    expect(t.server.log.map((l) => l.split(' ').take(2).join(' ')), [
      'POST /graphql',
    ]);
    final q = t.server.queryGraphql.single['query'] as String;
    for (final field in [
      'omzetHarian(hari: 7)',
      'berisikoHabis',
      'rekomendasiBesok(batas: 4)',
    ]) {
      expect(q, contains(field));
    }
    expect(d.omzet, 1284000);
    expect(d.dataSampai, DateTime(2026, 12, 13, 9, 41));
    expect(d.omzetHarian, hasLength(7));
    expect(d.berisikoHabis.single.selisih, -3);
    expect(d.rekomendasiBesok.last.metode, MetodePrediksi.seasonalNaive);
    expect(d.rekomendasiBesok.last.metode.pembanding, isTrue);
  });

  test('kasir ditolak: FORBIDDEN dipetakan ke kode 403', () async {
    final t = Tumpukan();
    await t.masuk('rina@roti.test');

    await expectLater(
      t.prediksi.dashboard(),
      throwsA(
        isA<GraphqlException>()
            .having((e) => e.kode, 'kode', 403)
            .having((e) => e.kodeGraphql, 'kodeGraphql', 'FORBIDDEN'),
      ),
    );
  });

  test('token kedaluwarsa: refresh lalu query diulang sekali', () async {
    final t = Tumpukan();
    await t.masuk('sari@roti.test');
    t.server.kedaluwarsakanAccess();

    final d = await t.prediksi.dashboard();

    expect(d.jumlahTransaksi, 46);
    expect(t.server.jumlahRefresh, 1);
  });

  test('produk tidak ditemukan: NOT_FOUND menjadi 404', () async {
    final t = Tumpukan();
    await t.masuk('sari@roti.test');

    await expectLater(
      t.prediksi.grafik(999),
      throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 404)),
    );
  });

  test('rekomendasi dikirim dengan tanggal ISO dan dibaca lengkap', () async {
    final t = Tumpukan();
    t.server.rekomendasi['2026-12-14'] = [
      rekomendasiUji(2, 'Croissant', 62, prediksi: 58, pengaman: 4),
    ];
    await t.masuk('sari@roti.test');

    final r = await t.prediksi.rekomendasi(DateTime(2026, 12, 14));

    expect(t.server.queryGraphql.last['variables'], {'tanggal': '2026-12-14'});
    expect(r.versiModel, 'v3');
    expect(r.faktorPengaman, 0.5);
    final c = r.rekomendasi.single;
    expect((c.prediksiBulat, c.pengaman, c.jumlah), (58, 4, 62));
  });

  test('risiko habis dipetakan menurut id produk', () async {
    final t = Tumpukan();
    t.server.risiko = [risikoUji(3, 'Pain au Chocolat', 12, 15)];
    await t.masuk('sari@roti.test');

    final r = await t.prediksi.berisikoHabis();

    expect(r.keys, [3]);
    expect(r[3]!.perkiraanTerjual, 15);
  });

  test('galat jaringan menghasilkan pesan yang bisa ditampilkan', () async {
    final t = Tumpukan();
    await t.masuk('sari@roti.test');
    t.server.saatGraphql = (_) async => jsonRes({'detail': 'gagal'}, 503);

    try {
      await t.prediksi.dashboard();
      fail('harus gagal');
    } catch (e) {
      expect(pesanGalat(e), 'gagal');
    }
  });
}
