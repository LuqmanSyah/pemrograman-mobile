import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// Abstraksi penyimpanan token agar test tidak membutuhkan plugin native.
abstract class TokenStorage {
  Future<String?> baca(String kunci);
  Future<void> tulis(String kunci, String nilai);
  Future<void> hapusSemua();
}

/// Disimpan terenkripsi: Keystore (Android) dan Keychain (iOS).
class SecureTokenStorage implements TokenStorage {
  final _storage = const FlutterSecureStorage();

  @override
  Future<String?> baca(String kunci) => _storage.read(key: kunci);

  @override
  Future<void> tulis(String kunci, String nilai) =>
      _storage.write(key: kunci, value: nilai);

  @override
  Future<void> hapusSemua() => _storage.deleteAll();
}

/// Penyimpanan di memori (berbasis `Map`) untuk pengujian.
class MemoryTokenStorage implements TokenStorage {
  MemoryTokenStorage([Map<String, String>? awal]) : isi = {...?awal};

  /// Isi penyimpanan; dibuka agar test dapat memeriksanya langsung.
  final Map<String, String> isi;

  @override
  Future<String?> baca(String kunci) async => isi[kunci];

  @override
  Future<void> tulis(String kunci, String nilai) async => isi[kunci] = nilai;

  @override
  Future<void> hapusSemua() async => isi.clear();
}
