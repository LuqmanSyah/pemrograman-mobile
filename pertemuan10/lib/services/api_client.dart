import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import '../config/api_config.dart';
import '../state/sesi.dart';
import 'api_util.dart';

/// `http.Client` pembungkus (pola *decorator*) untuk semua request ke API.
///
/// 1. Menambahkan header `Authorization: Bearer <accessToken>`.
/// 2. Tugas: bila respons 401, meminta token baru ke `/auth/refresh`,
///    menyimpannya, lalu mengulang request **sekali**.
/// 3. Tugas: bila refresh ditolak server (401/403), memanggil [hapusSesi]
///    sehingga aplikasi kembali ke Login. Bila server tidak dapat dihubungi
///    saat refresh, sesi dipertahankan.
class ApiClient extends http.BaseClient {
  ApiClient([http.Client? inner]) : _inner = inner ?? http.Client();

  final http.Client _inner;

  /// 401 dari path ini bukan tanda token kedaluwarsa (misalnya password
  /// salah saat login), jadi tidak memicu refresh.
  static const _tanpaRefresh = [
    '/auth/login',
    '/auth/register',
    '/auth/refresh',
  ];

  /// Refresh yang sedang berjalan.
  ///
  /// `static` agar dipakai bersama oleh semua `ApiClient` (milik `KegiatanApi`,
  /// `LaporanApi`, dan seterusnya): beberapa request yang mendapat 401
  /// bersamaan menunggu `Future` yang sama, sehingga hanya ada satu refresh.
  static Future<bool>? _refreshBerjalan;

  /// Untuk pengujian: apakah ada refresh yang belum selesai.
  @visibleForTesting
  static bool get sedangRefresh => _refreshBerjalan != null;

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    // Request hanya bisa dikirim sekali, jadi salinannya disiapkan lebih dulu
    // (sebelum header token dipasang) untuk dikirim ulang setelah refresh.
    final salinan = _salin(request);
    final tokenDikirim = _pasangToken(request);
    final res = await _inner.send(request);

    if (res.statusCode != 401 ||
        tokenDikirim == null || // tidak memakai token sesi
        salinan == null || // badan berupa stream, tidak bisa diulang
        _tanpaRefresh.any(request.url.path.endsWith)) {
      return res;
    }

    // Badan 401 dibaca ke memori: koneksinya bebas, dan respons ini tetap
    // dapat dikembalikan utuh bila refresh gagal.
    final ditolak = await _simpanDiMemori(res);
    if (!await _pastikanTokenBaru(tokenDikirim)) return ditolak;

    _pasangToken(salinan);
    return _inner.send(
      salinan,
    ); // hanya sekali; 401 berikutnya dikembalikan apa adanya
  }

  @override
  void close() => _inner.close();

  /// Mengembalikan true bila sudah ada access token yang lebih baru dari
  /// [tokenDikirim] sehingga request boleh diulang.
  Future<bool> _pastikanTokenBaru(String tokenDikirim) async {
    // Request lain sudah me-refresh setelah request ini dikirim: cukup ulangi.
    if (accessToken != tokenDikirim) return accessToken != null;
    return _refreshBerjalan ??= _refresh().whenComplete(
      () => _refreshBerjalan = null,
    );
  }

  Future<bool> _refresh() async {
    final refresh = refreshToken;
    if (refresh == null) {
      // Tidak ada cara memperbarui token: sama dengan refresh ditolak.
      await _keluar();
      return false;
    }

    final http.Response res;
    try {
      res = await _kirimRefresh(refresh).timeout(batasWaktu);
    } catch (_) {
      // Server tidak dapat dihubungi (offline, timeout): jangan logout.
      return false;
    }

    // Sesi berganti selama menunggu (misalnya pengguna menekan Keluar):
    // hasil refresh tidak boleh menghidupkan lagi sesi yang sudah dihapus.
    if (refreshToken != refresh) return false;

    switch (res.statusCode) {
      case 200:
        final token = _bacaPasanganToken(res.body);
        if (token == null) return false; // badan tidak sesuai skema Token
        try {
          await simpanToken(token.access, token.refresh);
        } catch (_) {
          // Gagal menulis ke storage; token di memori sudah diperbarui.
        }
        return true;
      case 401 || 403:
        // Refresh ditolak: kedaluwarsa, palsu, atau akun dinonaktifkan.
        await _keluar();
        return false;
      default:
        // 5xx, 429, dan sejenisnya: server bermasalah, sesi tetap sah.
        return false;
    }
  }

  Future<http.Response> _kirimRefresh(String refresh) async {
    final req = http.Request('POST', apiUri('/auth/refresh'))
      ..headers.addAll(headerJson)
      ..body = jsonEncode({'refresh_token': refresh});
    // Lewat _inner: tanpa header Authorization dan tanpa memicu refresh lagi.
    return http.Response.fromStream(await _inner.send(req));
  }

  static ({String access, String refresh})? _bacaPasanganToken(String body) {
    try {
      if (jsonDecode(body) case {
        'access_token': final String access,
        'refresh_token': final String refresh,
      }) {
        return (access: access, refresh: refresh);
      }
    } on FormatException {
      // Badan respons bukan JSON.
    }
    return null;
  }

  static Future<void> _keluar() async {
    try {
      await hapusSesi();
    } catch (_) {
      // Storage gagal dihapus; hapusSesi tetap mengosongkan sesi di memori.
    }
  }

  /// Memasang token sesi, kecuali pemanggil sudah mengisi header
  /// Authorization sendiri (misalnya `AuthApi.profil(token)` saat login).
  /// Mengembalikan token yang dipasang, atau null.
  static String? _pasangToken(http.BaseRequest request) {
    final token = accessToken;
    if (token == null || request.headers.containsKey('Authorization')) {
      return null;
    }
    request.headers['Authorization'] = 'Bearer $token';
    return token;
  }

  /// Salinan [r] untuk dikirim ulang, atau null bila badannya tidak bisa
  /// dibaca dua kali (`MultipartRequest`, `StreamedRequest`).
  static http.Request? _salin(http.BaseRequest r) {
    if (r is! http.Request) return null;
    return http.Request(r.method, r.url)
      ..headers.addAll(r.headers)
      ..bodyBytes = r.bodyBytes
      ..followRedirects = r.followRedirects
      ..maxRedirects = r.maxRedirects
      ..persistentConnection = r.persistentConnection;
  }

  static Future<http.StreamedResponse> _simpanDiMemori(
    http.StreamedResponse res,
  ) async {
    final bytes = await res.stream.toBytes();
    return http.StreamedResponse(
      http.ByteStream.fromBytes(bytes),
      res.statusCode,
      contentLength: bytes.length,
      request: res.request,
      headers: res.headers,
      isRedirect: res.isRedirect,
      persistentConnection: res.persistentConnection,
      reasonPhrase: res.reasonPhrase,
    );
  }
}
