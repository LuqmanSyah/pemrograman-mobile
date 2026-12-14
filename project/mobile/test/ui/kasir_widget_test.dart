import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pos/ui/kasir/view/kasir_view.dart';
import 'package:pos/ui/pembayaran/view/pembayaran_view.dart';
import 'package:pos/ui/struk/view/struk_view.dart';

import '../helpers.dart';

/// Ukuran ponsel 360 × 780 dp.
void ukuranPonsel(WidgetTester tester) {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 3;
  addTearDown(tester.view.reset);
}

Future<Tumpukan> bukaAplikasi(
  WidgetTester tester, {
  String email = 'rina@roti.test',
  ServerPalsu? server,
}) async {
  ukuranPonsel(tester);
  final t = Tumpukan(server: server);
  await tester.runAsync(() => t.masuk(email));
  await tester.pumpWidget(t.aplikasi());
  await tester.pumpAndSettle();
  return t;
}

Finder kartu(String nama) => find.widgetWithText(KartuProduk, nama);

Future<void> ketuk(WidgetTester tester, Finder f) async {
  await tester.ensureVisible(f);
  await tester.tap(f);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'katalog: harga Rupiah, stok, tanda Habis, filter dan cari (US-06)',
    (tester) async {
      await bukaAplikasi(tester);

      expect(find.text('Rp22.000'), findsOneWidget);
      expect(find.text('Stok 24'), findsOneWidget);
      expect(
        find.descendant(of: kartu('Banette'), matching: find.text('Habis')),
        findsOneWidget,
      );

      // Produk habis tidak bisa dipilih.
      await ketuk(tester, kartu('Banette'));
      expect(find.text('Lihat keranjang'), findsNothing);

      await ketuk(tester, find.widgetWithText(ChoiceChip, 'Pastri'));
      expect(kartu('Baguette Tradisional'), findsNothing);
      expect(kartu('Croissant'), findsOneWidget);

      await ketuk(tester, find.widgetWithText(ChoiceChip, 'Semua'));
      await tester.enterText(find.byType(TextField), 'bag');
      await tester.pumpAndSettle();
      expect(kartu('Baguette Tradisional'), findsOneWidget);
      expect(kartu('Croissant'), findsNothing);
    },
  );

  testWidgets('jual tunai dalam 3 layar: katalog, pembayaran, struk (NFR-10)', (
    tester,
  ) async {
    final t = await bukaAplikasi(tester);

    // Layar 1: katalog dan keranjang.
    await ketuk(tester, kartu('Baguette Tradisional'));
    await ketuk(tester, kartu('Croissant'));
    await ketuk(tester, kartu('Croissant'));
    expect(find.text('3 item'), findsOneWidget);
    expect(find.text('Rp52.000'), findsOneWidget);
    expect(
      find.descendant(of: kartu('Croissant'), matching: find.text('2')),
      findsOneWidget,
    );

    await ketuk(tester, find.text('Lihat keranjang'));
    expect(find.text('Keranjang · 3 item'), findsOneWidget);
    expect(find.text('Rp15.000 × 2'), findsOneWidget);
    await ketuk(tester, find.text('Bayar Rp52.000'));

    // Layar 2: pembayaran.
    expect(find.byType(PembayaranView), findsOneWidget);
    final selesaikan = find.widgetWithText(FilledButton, 'Selesaikan');
    expect(tester.widget<FilledButton>(selesaikan).onPressed, isNull);
    await ketuk(tester, find.text('Rp50.000'));
    expect(find.text('Kurang dari total belanja'), findsOneWidget);
    await ketuk(tester, find.text('Rp100.000'));
    expect(find.text('Rp48.000'), findsOneWidget);
    await ketuk(tester, selesaikan);

    // Layar 3: struk.
    expect(find.byType(StrukView), findsOneWidget);
    expect(find.text('Transaksi berhasil'), findsOneWidget);
    expect(find.text('TRX-20261213-0041'), findsOneWidget);
    expect(find.text('Rina Wulandari'), findsOneWidget);
    expect(find.text('2 × Rp15.000'), findsOneWidget);
    expect(find.text('Tunai'), findsOneWidget);
    expect(find.text('Rp100.000'), findsOneWidget);
    expect(find.text('Rp48.000'), findsOneWidget);
    expect(t.server.transaksi, hasLength(1));

    await ketuk(tester, find.text('Transaksi baru'));

    // Kembali ke katalog dengan keranjang kosong dan stok terbaru.
    expect(find.byType(KasirView), findsOneWidget);
    expect(find.text('Lihat keranjang'), findsNothing);
    expect(find.text('Stok 22'), findsOneWidget);
  });

  testWidgets('papan ketik pencarian tidak muncul lagi setelah transaksi', (
    tester,
  ) async {
    await bukaAplikasi(tester);
    await tester.enterText(find.byType(TextField), 'crois');
    await tester.pumpAndSettle();
    expect(tester.testTextInput.isVisible, isTrue);

    await ketuk(tester, kartu('Croissant'));
    await ketuk(tester, find.text('Lihat keranjang'));
    await ketuk(tester, find.text('Bayar Rp15.000'));
    await ketuk(tester, find.text('Uang pas'));
    await ketuk(tester, find.widgetWithText(FilledButton, 'Selesaikan'));
    await ketuk(tester, find.text('Transaksi baru'));

    expect(find.byType(KasirView), findsOneWidget);
    expect(find.text('crois'), findsOneWidget);
    expect(tester.testTextInput.isVisible, isFalse);
  });

  testWidgets('keranjang tetap ada saat berpindah tab (US-07 KP 6)', (
    tester,
  ) async {
    await bukaAplikasi(tester);
    await ketuk(tester, kartu('Croissant'));

    await ketuk(tester, find.text('Stok').last);
    await ketuk(tester, find.text('Kasir').last);

    expect(find.text('1 item'), findsOneWidget);
  });

  testWidgets('kosongkan keranjang meminta konfirmasi (US-07 KP 5)', (
    tester,
  ) async {
    await bukaAplikasi(tester);
    await ketuk(tester, kartu('Croissant'));
    await ketuk(tester, find.text('Lihat keranjang'));

    await ketuk(tester, find.widgetWithText(TextButton, 'Kosongkan'));
    expect(find.text('Kosongkan keranjang?'), findsOneWidget);
    await ketuk(tester, find.widgetWithText(TextButton, 'Batal'));
    expect(find.text('Keranjang · 1 item'), findsOneWidget);

    await ketuk(tester, find.widgetWithText(TextButton, 'Kosongkan'));
    await ketuk(
      tester,
      find.descendant(
        of: find.byType(AlertDialog),
        matching: find.text('Kosongkan'),
      ),
    );
    expect(find.text('Lihat keranjang'), findsNothing);
  });

  testWidgets(
    'stok kurang: pesan produk, keranjang utuh, tandai di keranjang (US-08 KP 4)',
    (tester) async {
      final t = await bukaAplikasi(tester);
      await ketuk(tester, kartu('Croissant'));
      await ketuk(tester, kartu('Croissant'));
      await ketuk(tester, find.text('Lihat keranjang'));
      await ketuk(tester, find.text('Bayar Rp30.000'));
      // Kasir lain menjual Croissant sampai tersisa 1.
      t.server.produk[1]['stok'] = 1;

      await ketuk(tester, find.text('Uang pas'));
      await ketuk(tester, find.widgetWithText(FilledButton, 'Selesaikan'));

      expect(
        find.text('Stok tidak cukup: Croissant (tersisa 1)'),
        findsOneWidget,
      );
      expect(find.byType(PembayaranView), findsOneWidget);
      expect(
        tester
            .widget<FilledButton>(
              find.widgetWithText(FilledButton, 'Selesaikan'),
            )
            .onPressed,
        isNull,
      );

      await ketuk(tester, find.text('Ubah keranjang'));
      await ketuk(tester, find.text('Lihat keranjang'));
      expect(find.text('Stok tersisa 1'), findsOneWidget);
      expect(find.text('Periksa stok keranjang'), findsOneWidget);
      await ketuk(tester, find.byTooltip('Kurangi Croissant'));
      expect(find.text('Bayar Rp15.000'), findsOneWidget);
    },
  );

  testWidgets(
    'riwayat kasir menampilkan transaksi dan membuka struknya (US-10)',
    (tester) async {
      final t = await bukaAplikasi(tester);
      await tester.runAsync(
        () => t.transaksi.bayarTunai(
          kunci: 'kunci-uji-1',
          item: {2: 1},
          uangDiterima: 20000,
        ),
      );

      await ketuk(tester, find.text('Riwayat').last);
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 50)),
      );
      await tester.pumpAndSettle();

      expect(find.textContaining('Hari ini'), findsOneWidget);
      expect(find.text('1 transaksi · 1 lunas · Rp15.000'), findsOneWidget);
      expect(find.text('Lunas'), findsOneWidget);

      await ketuk(tester, find.text('TRX-20261213-0041'));
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 50)),
      );
      await tester.pumpAndSettle();
      expect(find.byType(KartuStruk), findsOneWidget);
      expect(find.text('Rp5.000'), findsOneWidget);
    },
  );

  testWidgets('stok terkecil lebih dulu dengan tanda Habis (US-19)', (
    tester,
  ) async {
    await bukaAplikasi(tester);
    await ketuk(tester, find.text('Stok').last);

    final nama = tester
        .widgetList<Text>(
          find.descendant(
            of: find.byType(ListView),
            matching: find.byType(Text),
          ),
        )
        .map((t) => t.data)
        .toList();
    expect(nama.indexOf('Banette'), lessThan(nama.indexOf('Pain au Chocolat')));
    expect(
      nama.indexOf('Pain au Chocolat'),
      lessThan(nama.indexOf('Croissant')),
    );
    expect(find.text('Habis'), findsOneWidget);
    expect(find.textContaining('Diperbarui'), findsOneWidget);
  });

  testWidgets(
    'pemilik membuka Riwayat dari Dashboard dengan filter kasir (PRD 9.1)',
    (tester) async {
      await bukaAplikasi(tester, email: 'sari@roti.test');

      // Kartu Riwayat ada di bagian bawah Dashboard (P01).
      await tester.scrollUntilVisible(find.text('Riwayat transaksi'), 200);
      await ketuk(tester, find.text('Riwayat transaksi'));

      expect(find.text('Semua kasir'), findsOneWidget);
      expect(
        find.byType(NavigationBar),
        findsOneWidget,
        reason: 'navigasi bawah tetap tampil (P05)',
      );
      expect(find.byType(BackButton), findsOneWidget);
      await ketuk(tester, find.byType(BackButton));
      expect(find.text('Semua kasir'), findsNothing);
    },
  );
}
