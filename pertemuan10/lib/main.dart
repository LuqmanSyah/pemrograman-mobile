import 'package:flutter/material.dart';

import 'models/pengguna.dart';
import 'pages/beranda_page.dart';
import 'pages/cari_page.dart';
import 'pages/form_kegiatan_page.dart';
import 'pages/login_page.dart';
import 'pages/register_page.dart';
import 'pages/shell_page.dart';
import 'pages/status_server_page.dart';
import 'state/pengaturan.dart';
import 'state/sesi.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final settings = PengaturanState();
  await settings.load();
  // Setelah pengaturan dimuat: memulihkan token dan profil dari secure storage.
  await muatSesi();
  runApp(TabungKu(settings: settings));
}

class TabungKu extends StatefulWidget {
  const TabungKu({super.key, required this.settings});
  final PengaturanState settings;

  @override
  State<TabungKu> createState() => _TabungKuState();
}

class _TabungKuState extends State<TabungKu> {
  final _navigator = GlobalKey<NavigatorState>();

  @override
  void initState() {
    super.initState();
    pengguna.addListener(_saatSesiBerubah);
  }

  @override
  void dispose() {
    pengguna.removeListener(_saatSesiBerubah);
    super.dispose();
  }

  /// Setelah keluar (tombol Keluar atau auto-logout dari `ApiClient`),
  /// tutup semua halaman di atas '/' agar halaman Login langsung terlihat.
  void _saatSesiBerubah() {
    if (pengguna.value == null) {
      _navigator.currentState?.popUntil((route) => route.isFirst);
    }
  }

  @override
  Widget build(BuildContext context) {
    final settings = widget.settings;
    return ListenableBuilder(
      listenable: settings,
      builder: (_, child) => MaterialApp(
        navigatorKey: _navigator,
        title: 'TabungKu',
        debugShowCheckedModeBanner: false,
        theme: ThemeData(
          colorScheme: ColorScheme.fromSeed(seedColor: settings.warna),
          useMaterial3: true,
        ),
        darkTheme: ThemeData(
          colorScheme: ColorScheme.fromSeed(
            seedColor: settings.warna,
            brightness: Brightness.dark,
          ),
          useMaterial3: true,
        ),
        themeMode: settings.gelap ? ThemeMode.dark : ThemeMode.light,
        routes: {
          // Halaman awal dipilih berdasarkan sesi: belum login -> Login.
          '/': (_) => ValueListenableBuilder<Pengguna?>(
            valueListenable: pengguna,
            builder: (context, p, _) => p == null
                ? LoginPage(settings: settings)
                : ShellPage(settings: settings),
          ),
          '/daftar': (_) => const RegisterPage(),
          '/cari': (context) => const CariPage(),
          '/status': (context) => StatusServerPage(baseUrl: settings.apiUrl),
          '/form-kegiatan': (context) {
            final args =
                ModalRoute.of(context)!.settings.arguments
                    as FormKegiatanArguments;
            return FormKegiatanPage(
              item: args.item,
              initialDate: args.initialDate,
            );
          },
        },
      ),
    );
  }
}
