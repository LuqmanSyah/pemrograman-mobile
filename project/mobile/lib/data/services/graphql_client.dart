import 'dart:convert';

import '../../core/config/api_config.dart';
import 'api_client.dart';
import 'api_exception.dart';

/// Galat dari daftar `errors` pada respons GraphQL (pola pertemuan 10).
///
/// GraphQL membalas HTTP 200 walaupun gagal, jadi `extensions.code`
/// diterjemahkan ke [kode] HTTP yang setara dengan REST.
class GraphqlException extends ApiException {
  const GraphqlException(super.pesan, {super.kode, this.kodeGraphql});

  /// Isi `extensions.code` dari server, misalnya `NOT_FOUND`. Null untuk galat
  /// query itu sendiri (salah ketik nama field), yang berarti bug di aplikasi.
  final String? kodeGraphql;

  factory GraphqlException.dariGalat(Map<String, dynamic> galat) {
    final ext = galat['extensions'];
    final kodeGql = ext is Map<String, dynamic> ? ext['code'] as String? : null;
    final kode = switch (kodeGql) {
      'UNAUTHENTICATED' => 401,
      'FORBIDDEN' => 403,
      'NOT_FOUND' => 404,
      'BAD_USER_INPUT' => 400,
      'INTERNAL_SERVER_ERROR' => 500,
      _ => null,
    };
    return GraphqlException(
      galat['message'] as String? ?? 'Galat GraphQL',
      kode: kode,
      kodeGraphql: kodeGql,
    );
  }
}

/// Mengirim dokumen GraphQL ke `POST /graphql` (hanya baca, PRD 8.2).
///
/// Memakai [ApiClient] yang sama dengan REST, sehingga header token dan
/// refresh otomatis berlaku: token kedaluwarsa dibalas HTTP 401 oleh server,
/// lalu `ApiClient` me-refresh dan mengulang request.
class GraphqlClient {
  GraphqlClient(this._client);

  final ApiClient _client;

  /// Menjalankan [dokumen] dengan [variabel] dan mengembalikan isi `data`.
  ///
  /// Galat HTTP (401, 403, 5xx) dilempar sebagai [ApiException]; galat di
  /// `errors` dilempar sebagai [GraphqlException] (yang pertama saja).
  Future<Map<String, dynamic>> jalankan(
    String dokumen, [
    Map<String, Object?> variabel = const {},
  ]) async {
    final res = cekRespons(
      await _client
          .post(
            _client.uri('/graphql'),
            headers: {'Content-Type': 'application/json'},
            body: jsonEncode({'query': dokumen, 'variables': variabel}),
          )
          .timeout(batasWaktu),
    );

    final Object? body;
    try {
      body = jsonDecode(res.body);
    } on FormatException {
      throw ApiException('Respons GraphQL bukan JSON', kode: res.statusCode);
    }
    if (body case {'errors': [final Map<String, dynamic> galat, ...]}) {
      throw GraphqlException.dariGalat(galat);
    }
    if (body case {'data': final Map<String, dynamic> data}) return data;
    throw ApiException('Respons GraphQL tanpa data', kode: res.statusCode);
  }
}
