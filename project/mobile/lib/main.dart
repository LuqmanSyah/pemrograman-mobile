import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'app.dart';
import 'data/repositories/auth_repository.dart';
import 'data/repositories/prediksi_repository.dart';
import 'data/repositories/produk_repository.dart';
import 'data/repositories/transaksi_repository.dart';
import 'data/services/api_client.dart';
import 'data/services/auth_service.dart';
import 'data/services/graphql_client.dart';
import 'data/services/prediksi_service.dart';
import 'data/services/produk_service.dart';
import 'data/services/transaksi_service.dart';
import 'data/services/sesi_store.dart';
import 'data/services/token_storage.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Susunan lapisan data: Service -> Repository (NFR-12).
  final sesi = SesiStore(const SecureTokenStorage());
  final api = ApiClient(sesi);
  final auth = AuthRepository(service: AuthService(api), sesi: sesi);
  final produk = ProdukRepository(ProdukService(api));
  final transaksi = TransaksiRepository(TransaksiService(api));
  final prediksi = PrediksiRepository(PrediksiService(GraphqlClient(api)));

  // Sesi tersimpan dipulihkan sebelum layar pertama tampil (US-01 KP 4),
  // lalu profil disegarkan di latar belakang.
  await auth.pulihkanSesi();
  auth.segarkanProfil();

  runApp(
    MultiProvider(
      providers: [
        Provider<ApiClient>.value(value: api),
        ChangeNotifierProvider<AuthRepository>.value(value: auth),
        Provider<ProdukRepository>.value(value: produk),
        ChangeNotifierProvider<TransaksiRepository>.value(value: transaksi),
        Provider<PrediksiRepository>.value(value: prediksi),
      ],
      child: const PosApp(),
    ),
  );
}
