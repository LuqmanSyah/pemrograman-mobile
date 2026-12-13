import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pos/data/repositories/auth_repository.dart';
import 'package:pos/data/services/api_client.dart';
import 'package:pos/data/services/auth_service.dart';
import 'package:pos/data/services/sesi_store.dart';
import 'package:pos/data/services/token_storage.dart';

const base = 'http://server-uji:8000';

const profilRina = {
  'id': 1,
  'nama': 'Rina Wulandari',
  'email': 'rina@roti.test',
  'peran': 'kasir',
};
const profilSari = {
  'id': 2,
  'nama': 'Sari Pratiwi',
  'email': 'sari@roti.test',
  'peran': 'pemilik',
};

http.Response jsonRes(Object? body, int kode) => http.Response(
  jsonEncode(body),
  kode,
  headers: {'content-type': 'application/json'},
);

/// Meniru FastAPI POS: login, refresh, dan /users/me.
class ServerPalsu {
  /// email -> (password, profil).
  final akun = <String, ({String password, Map<String, Object> profil})>{
    'rina@roti.test': (password: 'Kasir12345', profil: profilRina),
    'sari@roti.test': (password: 'Pemilik123', profil: profilSari),
  };

  /// Akun yang dinonaktifkan admin.
  final nonaktif = <String>{};

  /// access token sah -> email.
  final tokenSah = <String, String>{};

  /// refresh token sah -> email.
  final refreshSah = <String, String>{};

  int _nomor = 0;
  int jumlahRefresh = 0;

  /// Catatan request: "METHOD /path [token]".
  final log = <String>[];

  /// Bila diisi, menggantikan perilaku bawaan /auth/refresh.
  Future<http.Response> Function()? saatRefresh;

  /// Bila diisi, menggantikan perilaku bawaan /users/me.
  Future<http.Response> Function()? saatProfil;

  late final client = MockClient(_tangani);

  ({String access, String refresh}) _terbitkan(String email) {
    _nomor++;
    final access = 'akses-$_nomor';
    final refresh = 'segar-$_nomor';
    tokenSah[access] = email;
    refreshSah[refresh] = email;
    return (access: access, refresh: refresh);
  }

  /// Membuat token sah tanpa melalui login (untuk sesi tersimpan).
  ({String access, String refresh}) terbitkanUntuk(String email) =>
      _terbitkan(email);

  /// Semua access token yang sudah terbit dianggap kedaluwarsa.
  void kedaluwarsakanAccess() => tokenSah.clear();

  Future<http.Response> _tangani(http.Request req) async {
    final token = req.headers['Authorization']?.replaceFirst('Bearer ', '');
    log.add('${req.method} ${req.url.path}${token == null ? '' : ' $token'}');

    switch (req.url.path) {
      case '/auth/login':
        final email = req.bodyFields['username']!;
        final a = akun[email];
        if (a == null || a.password != req.bodyFields['password']) {
          return jsonRes({'detail': 'Email atau password salah'}, 401);
        }
        if (nonaktif.contains(email)) {
          return jsonRes({'detail': 'Akun dinonaktifkan oleh admin'}, 403);
        }
        final t = _terbitkan(email);
        return jsonRes({
          'access_token': t.access,
          'refresh_token': t.refresh,
          'token_type': 'bearer',
        }, 200);
      case '/auth/refresh':
        jumlahRefresh++;
        if (saatRefresh case final f?) return f();
        final lama = (jsonDecode(req.body) as Map)['refresh_token'] as String;
        final email = refreshSah.remove(lama);
        if (email == null) {
          return jsonRes({
            'detail': 'Refresh token tidak valid atau sudah kedaluwarsa',
          }, 401);
        }
        if (nonaktif.contains(email)) {
          return jsonRes({'detail': 'Akun dinonaktifkan oleh admin'}, 403);
        }
        final t = _terbitkan(email);
        return jsonRes({
          'access_token': t.access,
          'refresh_token': t.refresh,
          'token_type': 'bearer',
        }, 200);
      case '/users/me':
        if (saatProfil case final f?) return f();
        final email = tokenSah[token];
        if (email == null) {
          return jsonRes({
            'detail': 'Token tidak valid atau sudah kedaluwarsa',
          }, 401);
        }
        if (nonaktif.contains(email)) {
          return jsonRes({'detail': 'Akun dinonaktifkan oleh admin'}, 403);
        }
        return jsonRes(akun[email]!.profil, 200);
      case '/khusus-pemilik':
        if (!tokenSah.containsKey(token)) {
          return jsonRes({'detail': 'Token tidak valid'}, 401);
        }
        return jsonRes({'detail': 'Akses hanya untuk peran: pemilik'}, 403);
    }
    return jsonRes({'detail': 'Not Found'}, 404);
  }
}

/// Susunan lapisan data yang sama dengan main.dart, dengan server palsu.
class Tumpukan {
  /// [klien] menggantikan server palsu, misalnya klien yang selalu offline.
  Tumpukan({
    ServerPalsu? server,
    Map<String, String>? storageAwal,
    http.Client? klien,
  }) : server = server ?? ServerPalsu(),
       storage = MemoryTokenStorage(storageAwal) {
    sesi = SesiStore(storage);
    api = ApiClient(sesi, inner: klien ?? this.server.client, baseUrl: base);
    auth = AuthRepository(service: AuthService(api), sesi: sesi);
  }

  final ServerPalsu server;
  final MemoryTokenStorage storage;
  late final SesiStore sesi;
  late final ApiClient api;
  late final AuthRepository auth;

  /// Isi storage untuk sesi tersimpan milik [profil].
  static Map<String, String> storageSesi(
    ServerPalsu server,
    Map<String, Object> profil,
  ) {
    final t = server.terbitkanUntuk(profil['email']! as String);
    return {
      SesiStore.kunciAccess: t.access,
      SesiStore.kunciRefresh: t.refresh,
      SesiStore.kunciProfil: jsonEncode(profil),
    };
  }
}
