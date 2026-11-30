import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config/api_config.dart';
import '../models/pengguna.dart';
import '../state/sesi.dart';
import 'api_client.dart';
import 'api_exception.dart';
import 'api_util.dart';

/// Pembungkus endpoint `/auth/...` dan `/users/me`.
class AuthApi {
  AuthApi({http.Client? client}) : _client = client ?? ApiClient();

  final http.Client _client;

  Pengguna _profil(http.Response res) =>
      Pengguna.fromJson(jsonDecode(res.body) as Map<String, dynamic>);

  /// POST /auth/register (JSON). Mengembalikan profil akun baru; belum login.
  Future<Pengguna> daftar(String nama, String email, String password) async {
    final res = cekRespons(
      await _client
          .post(
            apiUri('/auth/register'),
            headers: headerJson,
            body: jsonEncode({
              'nama': nama.trim(),
              'email': email.trim(),
              'password': password,
            }),
          )
          .timeout(batasWaktu),
    );
    return _profil(res);
  }

  /// POST /auth/login, lalu membaca profil dan menyimpan sesi.
  ///
  /// Login mengirim form: bila `body` berupa `Map<String, String>`, paket
  /// `http` otomatis memakai `application/x-www-form-urlencoded`.
  Future<Pengguna> masuk(String email, String password) async {
    final res = await _client
        .post(
          apiUri('/auth/login'),
          body: {'username': email.trim(), 'password': password},
        )
        .timeout(batasWaktu);
    if (res.statusCode != 200) throw ApiException.dariRespons(res);
    final body = jsonDecode(res.body) as Map<String, dynamic>;
    final token = body['access_token'] as String;

    final p = await profil(token);
    await simpanSesi(token, p, refresh: body['refresh_token'] as String?);
    return p;
  }

  /// GET /users/me memakai [token] tertentu. Dipakai saat login, sebelum
  /// token disimpan sebagai sesi.
  Future<Pengguna> profil(String token) async {
    final res = cekRespons(
      await _client
          .get(apiUri('/users/me'), headers: {'Authorization': 'Bearer $token'})
          .timeout(batasWaktu),
    );
    return _profil(res);
  }
}
