import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:provider/provider.dart';
import 'package:pos/app.dart';
import 'package:pos/data/repositories/auth_repository.dart';

import '../helpers.dart';

Widget aplikasi(Tumpukan t) => ChangeNotifierProvider<AuthRepository>.value(
  value: t.auth,
  child: const PosApp(),
);

Future<void> isiLogin(
  WidgetTester tester,
  String email,
  String password,
) async {
  await tester.enterText(find.byType(TextFormField).at(0), email);
  await tester.enterText(find.byType(TextFormField).at(1), password);
  await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
  await tester.pumpAndSettle();
}

List<String> labelNavigasi(WidgetTester tester) => tester
    .widgetList<NavigationDestination>(find.byType(NavigationDestination))
    .map((d) => d.label)
    .toList();

void main() {
  group('layar Login', () {
    testWidgets('belum login: tampil Login tanpa tombol daftar', (
      tester,
    ) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));

      expect(find.text('Toko Roti Senja'), findsOneWidget);
      expect(find.text('Masuk untuk mulai berjualan'), findsOneWidget);
      expect(find.textContaining('Daftar'), findsNothing);
    });

    testWidgets('isian kosong ditolak sebelum request dikirim', (tester) async {
      final t = Tumpukan();
      await tester.pumpWidget(aplikasi(t));

      await isiLogin(tester, '', '');

      expect(find.text('Email wajib diisi'), findsOneWidget);
      expect(find.text('Password wajib diisi'), findsOneWidget);
      expect(t.server.log, isEmpty);
    });

    testWidgets('password salah menampilkan banner galat', (tester) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));

      await isiLogin(tester, 'rina@roti.test', 'salah');

      expect(find.text('Email atau password salah'), findsOneWidget);
    });

    testWidgets('banner hilang saat pengguna mengetik ulang', (tester) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));
      await isiLogin(tester, 'rina@roti.test', 'salah');

      await tester.enterText(find.byType(TextFormField).at(1), 'Kasir1');
      await tester.pump();

      expect(find.text('Email atau password salah'), findsNothing);
    });

    testWidgets('tombol Masuk nonaktif selama request berjalan', (
      tester,
    ) async {
      final t = Tumpukan();
      final tahan = Completer<void>();
      final asli = t.server.saatProfil;
      t.server.saatProfil = () async {
        await tahan.future;
        t.server.saatProfil = asli;
        return jsonRes(profilRina, 200);
      };
      await tester.pumpWidget(aplikasi(t));

      await tester.enterText(
        find.byType(TextFormField).at(0),
        'rina@roti.test',
      );
      await tester.enterText(find.byType(TextFormField).at(1), 'Kasir12345');
      await tester.tap(find.byType(FilledButton));
      await tester.pump();

      final tombol = tester.widget<FilledButton>(find.byType(FilledButton));
      expect(tombol.onPressed, isNull);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      tahan.complete();
      await tester.pumpAndSettle();
    });
  });

  group('layar awal sesuai peran (US-01 KP 1)', () {
    testWidgets('kasir masuk ke Kasir dengan 4 tab', (tester) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));

      await isiLogin(tester, 'rina@roti.test', 'Kasir12345');

      expect(labelNavigasi(tester), ['Kasir', 'Riwayat', 'Stok', 'Profil']);
      expect(find.text('Kasir dikerjakan pada tahap M4.'), findsOneWidget);
    });

    testWidgets('pemilik masuk ke Dashboard dengan 5 tab', (tester) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));

      await isiLogin(tester, 'sari@roti.test', 'Pemilik123');

      expect(labelNavigasi(tester), [
        'Dashboard',
        'Kasir',
        'Prediksi',
        'Stok',
        'Profil',
      ]);
      expect(find.text('Dashboard dikerjakan pada tahap M5.'), findsOneWidget);
    });

    testWidgets('sesi tersimpan langsung membuka layar awal', (tester) async {
      final server = ServerPalsu();
      final t = Tumpukan(
        server: server,
        storageAwal: Tumpukan.storageSesi(server, profilSari),
      );
      await t.auth.pulihkanSesi();

      await tester.pumpWidget(aplikasi(t));

      expect(find.text('Toko Roti Senja'), findsNothing);
      expect(labelNavigasi(tester).first, 'Dashboard');
    });
  });

  group('Profil dan keluar', () {
    testWidgets('Profil menampilkan data akun', (tester) async {
      await tester.pumpWidget(aplikasi(Tumpukan()));
      await isiLogin(tester, 'rina@roti.test', 'Kasir12345');

      await tester.tap(find.text('Profil'));
      await tester.pumpAndSettle();

      expect(find.text('Rina Wulandari'), findsOneWidget);
      expect(find.text('rina@roti.test'), findsOneWidget);
      expect(find.text('RW'), findsOneWidget);
    });

    testWidgets('Keluar kembali ke Login dan menghapus sesi', (tester) async {
      final t = Tumpukan();
      await tester.pumpWidget(aplikasi(t));
      await isiLogin(tester, 'rina@roti.test', 'Kasir12345');
      await tester.tap(find.text('Profil'));
      await tester.pumpAndSettle();

      await tester.tap(find.widgetWithText(OutlinedButton, 'Keluar'));
      await tester.pumpAndSettle();

      expect(find.text('Masuk untuk mulai berjualan'), findsOneWidget);
      expect(t.storage.isi, isEmpty);
    });

    testWidgets('akun dinonaktifkan saat dipakai: kembali ke Login', (
      tester,
    ) async {
      final t = Tumpukan();
      await tester.pumpWidget(aplikasi(t));
      await isiLogin(tester, 'rina@roti.test', 'Kasir12345');

      t.server.nonaktif.add('rina@roti.test');
      await tester.runAsync(() => t.api.get(t.api.uri('/users/me')));
      await tester.pumpAndSettle();

      expect(find.text('Masuk untuk mulai berjualan'), findsOneWidget);
    });
  });
}
