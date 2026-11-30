import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pertemuan10/config/api_config.dart';
import 'package:pertemuan10/models/pengguna.dart';
import 'package:pertemuan10/pages/login_page.dart';
import 'package:pertemuan10/pages/pengaturan_page.dart';
import 'package:pertemuan10/pages/register_page.dart';
import 'package:pertemuan10/services/auth_api.dart';
import 'package:pertemuan10/services/token_storage.dart';
import 'package:pertemuan10/state/pengaturan.dart';
import 'package:pertemuan10/state/sesi.dart';

const profilBudi = {
  'id': 1,
  'nama': 'Budi Santoso',
  'email': 'budi@contoh.id',
  'target_harian': 20000,
};

http.Response jsonRes(Object? body, int kode) => http.Response(
  jsonEncode(body),
  kode,
  headers: {'content-type': 'application/json'},
);

/// Server palsu untuk register, login, dan profil.
MockClient serverAuth({
  Completer<void>? tahanLogin,
  int kodeLogin = 200,
  List<String>? log,
}) => MockClient((req) async {
  log?.add(req.url.path);
  switch (req.url.path) {
    case '/auth/register':
      return jsonRes(profilBudi, 201);
    case '/auth/login':
      await tahanLogin?.future;
      if (kodeLogin != 200) {
        return jsonRes({'detail': 'Email atau password salah'}, kodeLogin);
      }
      return jsonRes({
        'access_token': 'akses',
        'refresh_token': 'refresh',
        'token_type': 'bearer',
      }, 200);
    case '/users/me':
      return jsonRes(profilBudi, 200);
  }
  return jsonRes({'detail': 'Not Found'}, 404);
});

Finder field(String label) => find.widgetWithText(TextFormField, label);

void main() {
  setUp(() async {
    apiUrl.value = 'http://server-uji:8000';
    penyimpanToken = MemoryTokenStorage();
    await hapusSesi();
  });

  group('LoginPage', () {
    Future<void> buka(WidgetTester tester, http.Client client) =>
        tester.pumpWidget(
          MaterialApp(
            home: LoginPage(
              settings: PengaturanState(),
              api: AuthApi(client: client),
            ),
          ),
        );

    testWidgets('form kosong tidak dikirim', (tester) async {
      var dikirim = false;
      await buka(
        tester,
        MockClient((_) async {
          dikirim = true;
          return http.Response('', 500);
        }),
      );
      await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
      await tester.pump();

      expect(find.text('Email wajib diisi'), findsOneWidget);
      expect(find.text('Password wajib diisi'), findsOneWidget);
      expect(dikirim, isFalse);
    });

    testWidgets('tombol tampilkan/sembunyikan password', (tester) async {
      await buka(tester, serverAuth());
      TextField password() => tester.widget<TextField>(
        find.descendant(
          of: field('Password'),
          matching: find.byType(TextField),
        ),
      );

      expect(password().obscureText, isTrue);
      await tester.tap(find.byTooltip('Tampilkan password'));
      await tester.pump();
      expect(password().obscureText, isFalse);
      await tester.tap(find.byTooltip('Sembunyikan password'));
      await tester.pump();
      expect(password().obscureText, isTrue);
    });

    testWidgets('Masuk menampilkan loading lalu menyimpan sesi', (
      tester,
    ) async {
      final tahan = Completer<void>();
      await buka(tester, serverAuth(tahanLogin: tahan));
      await tester.enterText(field('Email'), 'budi@contoh.id');
      await tester.enterText(field('Password'), 'rahasia123');
      await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
      await tester.pump();

      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      final tombol = tester.widget<FilledButton>(find.byType(FilledButton));
      expect(tombol.onPressed, isNull, reason: 'tombol nonaktif saat memuat');

      tahan.complete();
      await tester.pumpAndSettle();
      expect(pengguna.value?.nama, 'Budi Santoso');
      expect(accessToken, 'akses');
    });

    testWidgets('login gagal menampilkan pesan dari server', (tester) async {
      await buka(tester, serverAuth(kodeLogin: 401));
      await tester.enterText(field('Email'), 'budi@contoh.id');
      await tester.enterText(field('Password'), 'salah');
      await tester.tap(find.widgetWithText(FilledButton, 'Masuk'));
      await tester.pumpAndSettle();

      expect(find.text('Email atau password salah'), findsOneWidget);
      expect(pengguna.value, isNull);
      expect(find.text('Masuk'), findsOneWidget); // loading selesai
    });
  });

  group('RegisterPage', () {
    /// Aplikasi mini dengan rute '/' seperti main.dart dan RegisterPage
    /// yang sudah dibuka di atasnya.
    Future<void> bukaDaftar(WidgetTester tester, http.Client client) async {
      await tester.pumpWidget(
        MaterialApp(
          routes: {
            '/': (_) => ValueListenableBuilder<Pengguna?>(
              valueListenable: pengguna,
              builder: (_, p, _) => p == null
                  ? const Scaffold(body: Text('HALAMAN LOGIN'))
                  : const Scaffold(body: Text('HALAMAN HARI INI')),
            ),
            '/daftar': (_) => RegisterPage(api: AuthApi(client: client)),
          },
        ),
      );
      tester.state<NavigatorState>(find.byType(Navigator)).pushNamed('/daftar');
      await tester.pumpAndSettle();
    }

    Future<void> isi(
      WidgetTester tester, {
      String password = 'rahasia123',
      String ulangi = 'rahasia123',
    }) async {
      await tester.enterText(field('Nama'), 'Budi Santoso');
      await tester.enterText(field('Email'), 'budi@contoh.id');
      await tester.enterText(field('Password'), password);
      await tester.enterText(field('Ulangi password'), ulangi);
      await tester.tap(find.widgetWithText(FilledButton, 'Daftar'));
      await tester.pumpAndSettle();
    }

    testWidgets('password lemah dan ulangi password berbeda ditolak', (
      tester,
    ) async {
      await bukaDaftar(tester, serverAuth());
      await isi(tester, password: 'hanyahuruf', ulangi: 'beda');

      expect(
        find.text(
          'Password harus mengandung minimal satu huruf dan satu angka',
        ),
        findsOneWidget,
      );
      expect(find.text('Password tidak sama'), findsOneWidget);
      expect(pengguna.value, isNull);
    });

    testWidgets('Next di keyboard melompat ke field berikutnya', (
      tester,
    ) async {
      await bukaDaftar(tester, serverAuth());
      EditableText editable(String label) => tester.widget<EditableText>(
        find.descendant(of: field(label), matching: find.byType(EditableText)),
      );

      await tester.tap(field('Password'));
      await tester.pump();
      expect(editable('Password').focusNode.hasFocus, isTrue);

      // Bukan ke tombol mata (suffix) milik field Password.
      await tester.testTextInput.receiveAction(TextInputAction.next);
      await tester.pump();
      expect(editable('Ulangi password').focusNode.hasFocus, isTrue);
    });

    testWidgets('daftar berhasil langsung login ke Hari Ini', (tester) async {
      final log = <String>[];
      await bukaDaftar(tester, serverAuth(log: log));
      await isi(tester);

      expect(log, ['/auth/register', '/auth/login', '/users/me']);
      expect(pengguna.value?.email, 'budi@contoh.id');
      expect(find.byType(RegisterPage), findsNothing);
      expect(find.text('HALAMAN HARI INI'), findsOneWidget);
    });
  });

  group('PengaturanPage', () {
    testWidgets('kartu akun dan tombol Keluar dengan konfirmasi', (
      tester,
    ) async {
      await simpanSesi('akses', Pengguna.fromJson(profilBudi));
      await tester.pumpWidget(
        MaterialApp(home: PengaturanPage(settings: PengaturanState())),
      );

      expect(find.text('Budi Santoso'), findsOneWidget);
      expect(find.text('budi@contoh.id'), findsOneWidget);
      expect(find.text('BS'), findsOneWidget);

      // Batal: tetap login.
      await tester.tap(find.widgetWithText(OutlinedButton, 'Keluar'));
      await tester.pumpAndSettle();
      expect(find.text('Keluar dari akun?'), findsOneWidget);
      await tester.tap(find.text('Batal'));
      await tester.pumpAndSettle();
      expect(pengguna.value, isNotNull);

      // Keluar: sesi dihapus dan kartu akun hilang.
      await tester.tap(find.widgetWithText(OutlinedButton, 'Keluar'));
      await tester.pumpAndSettle();
      await tester.tap(find.widgetWithText(FilledButton, 'Keluar'));
      await tester.pumpAndSettle();
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
      expect(find.text('Budi Santoso'), findsNothing);
    });
  });
}
