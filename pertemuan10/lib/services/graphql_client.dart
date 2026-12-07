import 'dart:convert';

import 'package:http/http.dart' as http;

import '../config/api_config.dart';
import 'api_client.dart';
import 'api_exception.dart';
import 'api_util.dart';

/// Galat dari daftar `errors` pada respons GraphQL.
///
/// GraphQL membalas HTTP 200 walaupun gagal, jadi kode di `extensions.code`
/// diterjemahkan ke [kode] HTTP yang setara dengan REST. Dengan begitu kode
/// yang memeriksa `e.kode == 404` tetap berfungsi untuk kedua sumber.
class GraphqlException extends ApiException {
  const GraphqlException(super.pesan, {super.kode, this.kodeGraphql});

  /// Isi `extensions.code` dari server, misalnya `NOT_FOUND`. Null untuk galat
  /// query itu sendiri (salah ketik nama field), yang berarti bug di aplikasi.
  final String? kodeGraphql;

  factory GraphqlException.dariGalat(Map<String, dynamic> galat) {
    final ext = galat['extensions'];
    final kodeGql = ext is Map<String, dynamic> ? ext['code'] as String? : null;
    final detail = ext is Map<String, dynamic> ? ext['detail'] : null;

    // BAD_USER_INPUT dari Pydantic membawa `detail` dengan bentuk yang sama
    // seperti `detail` 422 di REST; pesannya dirapikan dengan cara yang sama.
    final pesan = detail is List && detail.isNotEmpty
        ? detail
              .map(
                (e) => (e['msg'] as String).replaceFirst('Value error, ', ''),
              )
              .join('\n')
        : galat['message'] as String? ?? 'Galat GraphQL';

    final kode = switch (kodeGql) {
      'UNAUTHENTICATED' => 401,
      'NOT_FOUND' => 404,
      // Galat validasi Pydantic (422) atau aturan seperti rentang tanggal (400).
      'BAD_USER_INPUT' => detail is List ? 422 : 400,
      'INTERNAL_SERVER_ERROR' => 500,
      _ => null,
    };
    return GraphqlException(pesan, kode: kode, kodeGraphql: kodeGql);
  }
}

/// Mengirim dokumen GraphQL ke `POST /graphql`.
///
/// Bawaannya memakai [ApiClient], sehingga header token dan auto-refresh
/// berlaku sama seperti REST: server membalas HTTP 401 untuk token
/// kedaluwarsa, lalu `ApiClient` me-refresh dan mengulang request.
class GraphqlClient {
  GraphqlClient({http.Client? client}) : _client = client ?? ApiClient();

  final http.Client _client;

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
            apiUri('/graphql'),
            headers: headerJson,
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
