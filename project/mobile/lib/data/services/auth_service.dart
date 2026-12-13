import 'dart:convert';

import '../../core/config/api_config.dart';
import '../models/pengguna.dart';
import 'api_client.dart';
import 'api_exception.dart';

/// Pasangan token dari `POST /auth/login`.
typedef PasanganToken = ({String access, String refresh});

/// Pembungkus endpoint `/auth/login` dan `/users/me`. Tidak menyimpan apa pun;
/// menyimpan sesi adalah tugas [AuthRepository].
class AuthService {
  AuthService(this._client);

  final ApiClient _client;

  /// POST /auth/login dengan form `username` (berisi email) dan `password`.
  /// Bila `body` berupa `Map<String, String>`, paket `http` otomatis memakai
  /// `application/x-www-form-urlencoded`.
  Future<PasanganToken> login(String email, String password) async {
    final res = cekRespons(
      await _client
          .post(
            _client.uri('/auth/login'),
            body: {'username': email, 'password': password},
          )
          .timeout(batasWaktu),
    );
    final body = jsonDecode(res.body);
    if (body case {
      'access_token': final String access,
      'refresh_token': final String refresh,
    }) {
      return (access: access, refresh: refresh);
    }
    throw const ApiException('Respons login tidak sesuai');
  }

  /// GET /users/me. Bila [token] diisi, token itu yang dipakai (saat login,
  /// sebelum sesi disimpan); bila tidak, token sesi dipasang [ApiClient].
  Future<Pengguna> profil({String? token}) async {
    final res = cekRespons(
      await _client
          .get(
            _client.uri('/users/me'),
            headers: token == null ? null : {'Authorization': 'Bearer $token'},
          )
          .timeout(batasWaktu),
    );
    return Pengguna.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }
}
