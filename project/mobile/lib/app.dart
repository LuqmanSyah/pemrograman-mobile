import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:provider/provider.dart';

import 'core/theme/app_theme.dart';
import 'data/repositories/auth_repository.dart';
import 'ui/login/view/login_view.dart';
import 'ui/shell/view/shell_view.dart';

/// Akar aplikasi. Layar awal dipilih dari sesi: belum login -> Login,
/// sudah login -> navigasi sesuai peran (US-01 KP 1).
///
/// Dependensi (repository) disediakan pemanggil lewat `Provider`, sehingga
/// test dapat mengganti server dengan `MockClient`.
class PosApp extends StatelessWidget {
  const PosApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'POS Toko Roti Senja',
    debugShowCheckedModeBanner: false,
    theme: AppTheme.light,
    // Teks bawaan Material (pemilih tanggal, dialog) dalam Bahasa Indonesia.
    locale: const Locale('id'),
    supportedLocales: const [Locale('id')],
    localizationsDelegates: GlobalMaterialLocalizations.delegates,
    home: Consumer<AuthRepository>(
      builder: (context, auth, _) => switch (auth.pengguna) {
        null => const LoginView(),
        // Key per akun: berganti akun selalu mulai dari tab pertama.
        final p => ShellView(key: ValueKey(p.id), peran: p.peran),
      },
    ),
  );
}
