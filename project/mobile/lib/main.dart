import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'app.dart';
import 'data/repositories/auth_repository.dart';
import 'data/services/api_client.dart';
import 'data/services/auth_service.dart';
import 'data/services/sesi_store.dart';
import 'data/services/token_storage.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Susunan lapisan data: Service -> Repository (NFR-12).
  final sesi = SesiStore(const SecureTokenStorage());
  final api = ApiClient(sesi);
  final auth = AuthRepository(service: AuthService(api), sesi: sesi);

  // Sesi tersimpan dipulihkan sebelum layar pertama tampil (US-01 KP 4),
  // lalu profil disegarkan di latar belakang.
  await auth.pulihkanSesi();
  auth.segarkanProfil();

  runApp(
    MultiProvider(
      providers: [
        Provider<ApiClient>.value(value: api),
        ChangeNotifierProvider<AuthRepository>.value(value: auth),
      ],
      child: const PosApp(),
    ),
  );
}
