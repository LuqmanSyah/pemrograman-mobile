import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:pertemuan10/main.dart';
import 'package:pertemuan10/models/pengguna.dart';
import 'package:pertemuan10/services/token_storage.dart';
import 'package:pertemuan10/state/pengaturan.dart';
import 'package:pertemuan10/state/sesi.dart';

const budi = Pengguna(id: 1, nama: 'Budi Santoso', email: 'budi@contoh.id');

void main() {
  setUp(() async {
    penyimpanToken = MemoryTokenStorage();
    await hapusSesi();
  });

  testWidgets('Belum login: aplikasi dibuka di halaman Login', (tester) async {
    await tester.pumpWidget(TabungKu(settings: PengaturanState()));
    await tester.pump();

    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Daftar'), findsOneWidget);
    expect(find.text('Status server'), findsOneWidget);
    expect(find.text('Hari ini'), findsNothing);
  });

  testWidgets('Sudah login: navigasi utama dan inisial di AppBar', (
    tester,
  ) async {
    await simpanSesi('akses', budi, refresh: 'refresh');
    await tester.pumpWidget(TabungKu(settings: PengaturanState()));
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('TabungKu'), findsOneWidget);
    expect(find.text('Hari ini'), findsOneWidget);
    expect(find.text('Laporan'), findsOneWidget);
    expect(find.text('Pengaturan'), findsOneWidget);
    // Latihan 4.
    expect(
      find.descendant(of: find.byType(AppBar), matching: find.text('BS')),
      findsOneWidget,
    );
  });

  testWidgets('Login lalu keluar mengganti halaman tanpa restart', (
    tester,
  ) async {
    await tester.pumpWidget(TabungKu(settings: PengaturanState()));
    await tester.pump();
    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);

    await tester.runAsync(() => simpanSesi('akses', budi));
    await tester.pump();
    expect(find.text('Hari ini'), findsOneWidget);

    await tester.runAsync(hapusSesi);
    await tester.pump();
    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);
  });

  testWidgets('Auto-logout menutup halaman yang sedang terbuka', (
    tester,
  ) async {
    await simpanSesi('akses', budi);
    await tester.pumpWidget(TabungKu(settings: PengaturanState()));
    await tester.pump();

    await tester.tap(find.byTooltip('Cari kegiatan'));
    await tester.pumpAndSettle();
    expect(find.text('Cari kegiatan'), findsOneWidget);

    // Misalnya ApiClient memanggil hapusSesi() karena refresh ditolak.
    await tester.runAsync(hapusSesi);
    await tester.pumpAndSettle();
    expect(find.text('Cari kegiatan'), findsNothing);
    expect(find.widgetWithText(FilledButton, 'Masuk'), findsOneWidget);
  });
}
