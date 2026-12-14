import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pos/ui/dashboard/viewmodel/dashboard_viewmodel.dart';
import 'package:pos/ui/prediksi/viewmodel/prediksi_viewmodel.dart';
import 'package:pos/ui/stok/viewmodel/stok_viewmodel.dart';

import '../helpers.dart';
import 'kasir_widget_test.dart' show bukaAplikasi, ketuk, ukuranPonsel;

Map<String, Object?> titik(String tanggal, double? nilai, {int? rek}) => {
  'tanggal': tanggal,
  'nilai': nilai,
  'rekomendasi': rek,
  'tutup': nilai == null,
};

void main() {
  final besok = DateTime(2026, 12, 14);

  group('DashboardViewModel (US-28)', () {
    test('memuat, lalu memuat ulang setelah transaksi baru', () async {
      final t = Tumpukan();
      await t.masuk('sari@roti.test');
      final vm = DashboardViewModel(t.prediksi, t.transaksi);

      await vm.muat();
      expect(vm.data!.omzet, 1284000);
      final sebelum = t.server.queryGraphql.length;

      await t.transaksi.bayarTunai(
        kunci: 'kunci-dashboard',
        item: {2: 1},
        uangDiterima: 15000,
      );
      await Future<void>.delayed(Duration.zero);
      expect(t.server.queryGraphql.length, sebelum + 1);
      vm.dispose();
    });

    test('galat tanpa data lama: data null dan pesan galat terisi', () async {
      final t = Tumpukan();
      await t.masuk('sari@roti.test');
      t.server.saatGraphql = (_) async => jsonRes({'detail': 'API mati'}, 503);
      final vm = DashboardViewModel(t.prediksi, t.transaksi);

      await vm.muat();

      expect(vm.data, isNull);
      expect(vm.galat, 'API mati');
    });
  });

  group('PrediksiViewModel (US-20, US-21)', () {
    test(
      'bawaan rekomendasi besok; hari ini dan 7 hari dimuat saat dipilih',
      () async {
        final t = Tumpukan();
        t.server.rekomendasi['2026-12-14'] = [
          rekomendasiUji(2, 'Croissant', 62),
        ];
        t.server.rekomendasi['2026-12-13'] = [rekomendasiUji(1, 'Baguette', 9)];
        t.server.daftarPrediksi = [
          {
            'produk': {'id': 2, 'nama': 'Croissant'},
            'metode': 'model',
            'total': 345.6,
            'hari': [titik('2026-12-13', 50)],
          },
          {
            'produk': {'id': 9, 'nama': 'Kue Musiman'},
            'metode': 'rata_rata_7',
            'total': 0.0,
            'hari': [titik('2026-12-13', 0)],
          },
        ];
        await t.masuk('sari@roti.test');
        final vm = PrediksiViewModel(
          t.prediksi,
          sekarang: () => DateTime(2026, 12, 13, 21),
        );

        await vm.muat();
        expect(vm.tanggal(vm.hari), besok);
        expect(vm.rekomendasi!.rekomendasi.single.nama, 'Croissant');

        vm.pilihHari(HariRekomendasi.hariIni);
        await Future<void>.delayed(Duration.zero);
        expect(vm.rekomendasi!.rekomendasi.single.nama, 'Baguette');

        vm.pilihTab(TabPrediksi.tujuhHari);
        await Future<void>.delayed(Duration.zero);
        expect(vm.tujuhHari!.map((p) => p.nama), ['Croissant', 'Kue Musiman']);
        expect(vm.tujuhHari!.last.metode.pembanding, isTrue);
        vm.dispose();
      },
    );
  });

  group('Stok pemilik (US-19 KP 2)', () {
    test('kasir tidak meminta data risiko', () async {
      final t = Tumpukan();
      await t.masuk('rina@roti.test');
      final vm = StokViewModel(t.produk, t.transaksi);

      await vm.muat();

      expect(vm.tampilkanRisiko, isFalse);
      expect(t.server.queryGraphql, isEmpty);
    });

    test('galat data risiko tidak menggagalkan layar Stok', () async {
      final t = Tumpukan();
      await t.masuk('sari@roti.test');
      t.server.saatGraphql = (_) async => jsonRes({'detail': 'mati'}, 503);
      final vm = StokViewModel(t.produk, t.transaksi, prediksi: t.prediksi);

      await vm.muat();

      expect(vm.galat, isNull);
      expect(vm.daftar, isNotEmpty);
      expect(vm.jumlahBerisiko, 0);
    });
  });

  group('layar pemilik', () {
    testWidgets('Dashboard P01: ringkasan, risiko, rekomendasi besok', (
      tester,
    ) async {
      final t = await bukaAplikasi(tester, email: 'sari@roti.test');
      expect(t.server.queryGraphql, hasLength(1));
      expect(
        t.server.queryGraphql.single['query'],
        contains('query Dashboard'),
      );

      expect(find.text('Rp1.284.000'), findsOneWidget);
      expect(find.text('sampai 09.41'), findsOneWidget);
      expect(find.text('3 non-tunai'), findsOneWidget);
      expect(find.text('Min, 13 Des'), findsOneWidget);
      expect(find.byType(BarChart), findsOneWidget);
      expect(find.text('Pain au Chocolat'), findsOneWidget);
      expect(find.text('−3'), findsOneWidget);
      await tester.scrollUntilVisible(find.text('pembanding'), 200);
      expect(find.text('62 pcs'), findsOneWidget);
      expect(find.text('11 pcs'), findsOneWidget);
    });

    testWidgets('Dashboard P07: galat lalu Coba lagi berhasil', (tester) async {
      ukuranPonsel(tester);
      final t = Tumpukan();
      await tester.runAsync(() => t.masuk('sari@roti.test'));
      t.server.saatGraphql = (_) async => jsonRes({'detail': 'API mati'}, 503);
      await tester.pumpWidget(t.aplikasi());
      await tester.pumpAndSettle();

      expect(find.text('Data tidak dapat dimuat'), findsOneWidget);
      t.server.saatGraphql = null;
      await ketuk(tester, find.text('Coba lagi'));
      expect(find.text('Rp1.284.000'), findsOneWidget);
    });

    testWidgets(
      'Lihat stok membuka tab Stok dengan tanda berisiko habis (P04)',
      (tester) async {
        // Semua tab dibangun saat login (IndexedStack): data disiapkan dulu.
        final server = ServerPalsu()
          ..risiko = [risikoUji(3, 'Pain au Chocolat', 12, 15)];
        await bukaAplikasi(tester, email: 'sari@roti.test', server: server);

        await ketuk(tester, find.text('Lihat stok ›'));

        expect(
          find.text('1 produk berisiko habis sebelum tutup'),
          findsOneWidget,
        );
        expect(find.text('Berisiko habis −3'), findsOneWidget);
      },
    );

    testWidgets('Prediksi P02 lalu detail produk P03', (tester) async {
      final t = Tumpukan();
      final besokIso = DateTime.now().add(const Duration(days: 1));
      final kunci =
          '${besokIso.year}-${besokIso.month.toString().padLeft(2, '0')}-${besokIso.day.toString().padLeft(2, '0')}';
      t.server.rekomendasi[kunci] = [
        rekomendasiUji(2, 'Croissant', 62, prediksi: 58, pengaman: 4),
        rekomendasiUji(
          4,
          'Banette',
          11,
          prediksi: 9,
          pengaman: 2,
          metode: 'seasonal_naive',
        ),
      ];
      t.server.grafik[2] = {
        'produk': {'nama': 'Croissant'},
        'metode': 'model',
        'wape': 0.18,
        'aktual': [
          for (var i = 0; i < 28; i++)
            {
              'tanggal': '2026-11-${(14 + i % 16).toString().padLeft(2, '0')}',
              'unit': i % 7 == 2 ? null : 40 + i,
            },
        ],
        'prediksi': [
          titik('2026-12-14', 57.6, rek: 62),
          titik('2026-12-15', 49, rek: 53),
          titik('2026-12-16', null),
        ],
      };
      await bukaAplikasi(tester, email: 'sari@roti.test', server: t.server);

      await ketuk(tester, find.text('Prediksi'));
      expect(
        find.text('Prediksi 58 + pengaman 4 − stok layak 0'),
        findsOneWidget,
      );
      expect(find.text('pembanding'), findsOneWidget);
      expect(find.textContaining('Model aktif v3 (LightGBM)'), findsOneWidget);

      await ketuk(tester, find.text('Croissant'));
      expect(find.text('Model LightGBM · WAPE 18%'), findsOneWidget);
      expect(find.byType(LineChart), findsOneWidget);
      expect(find.text('Tutup'), findsOneWidget);
      expect(find.text('62'), findsOneWidget);
      expect(find.byType(NavigationBar), findsOneWidget);
    });
  });
}
