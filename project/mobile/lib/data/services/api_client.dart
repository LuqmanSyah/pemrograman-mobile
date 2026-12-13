import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../core/config/api_config.dart';
import 'api_exception.dart';
import 'sesi_store.dart';

/// `http.Client` pembungkus untuk semua request ke backend (REST dan GraphQL).
///
/// 1. Memasang header `Authorization: Bearer <access token>` dari [SesiStore].
/// 2. Bila respons 401, menukar refresh token di `/auth/refresh`, lalu
///    mengulang request **sekali** (US-01 KP 4).
/// 3. Bila refresh ditolak (401/403) atau akun dinonaktifkan (403 dengan
///    [pesanAkunNonaktif]), sesi dihapus sehingga aplikasi kembali ke Login.
///    Bila server tidak dapat dihubungi saat refresh, sesi dipertahankan.
///
/// Satu instance dipakai bersama seluruh aplikasi, sehingga beberapa request
/// yang mendapat 401 bersamaan hanya memicu satu refresh.
class ApiClient extends http.BaseClient {
  ApiClient(this._sesi, {http.Client? inner, this.baseUrl = apiUrl})
    : _inner = inner ?? http.Client();

  final SesiStore _sesi;
  final http.Client _inner;
  final String baseUrl;

  /// 401 dari path ini bukan tanda token kedaluwarsa (misalnya password salah
  /// saat login), jadi tidak memicu refresh.
  static const _tanpaRefresh = ['/auth/login', '/auth/refresh'];

  Future<bool>? _refreshBerjalan;

  /// URL lengkap untuk [path], misalnya `uri('/users/me')`.
  Uri uri(String path, [Map<String, String>? query]) =>
      Uri.parse('$baseUrl$path')
          .replace(queryParameters: (query?.isEmpty ?? true) ? null : query);

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async {
    // Request hanya bisa dikirim sekali, jadi salinannya disiapkan lebih dulu
    // (sebelum header token dipasang) untuk dikirim ulang setelah refresh.
    final salinan = _salin(request);
    final tokenDikirim = _pasangToken(request);
    final res = await _inner.send(request);

    if (res.statusCode == 403 && tokenDikirim != null) {
      // Akun dinonaktifkan admin saat sesi berjalan (US-02 KP 3): keluar.
      final bytes = await res.stream.toBytes();
      final body = utf8.decode(bytes, allowMalformed: true);
      if (ApiException.bacaDetail(body) == pesanAkunNonaktif) {
        await _sesi.hapus();
      }
      return _dariBytes(res, bytes);
    }

    if (res.statusCode != 401 ||
        tokenDikirim == null || // tidak memakai token sesi
        salinan == null || // badan berupa stream, tidak bisa diulang
        _tanpaRefresh.any(request.url.path.endsWith)) {
      return res;
    }

    // Badan 401 dibaca ke memori agar tetap bisa dikembalikan utuh bila
    // refresh gagal.
    final ditolak = _dariBytes(res, await res.stream.toBytes());
    if (!await _pastikanTokenBaru(tokenDikirim)) return ditolak;

    _pasangToken(salinan);
    // Hanya sekali; 401 berikutnya dikembalikan apa adanya.
    return _inner.send(salinan);
  }

  @override
  void close() => _inner.close();

  /// True bila sudah ada access token yang lebih baru dari [tokenDikirim].
  Future<bool> _pastikanTokenBaru(String tokenDikirim) async {
    // Request lain sudah me-refresh setelah request ini dikirim: cukup ulangi.
    if (_sesi.accessToken != tokenDikirim) return _sesi.accessToken != null;
    return _refreshBerjalan ??= _refresh().whenComplete(
      () => _refreshBerjalan = null,
    );
  }

  Future<bool> _refresh() async {
    final refresh = _sesi.refreshToken;
    if (refresh == null) {
      await _sesi.hapus();
      return false;
    }

    final http.Response res;
    try {
      final req = http.Request('POST', uri('/auth/refresh'))
        ..headers['Content-Type'] = 'application/json'
        ..body = jsonEncode({'refresh_token': refresh});
      // Lewat _inner: tanpa header Authorization dan tanpa memicu refresh lagi.
      res = await http.Response.fromStream(await _inner.send(req))
          .timeout(batasWaktu);
    } catch (_) {
      // Server tidak dapat dihubungi (offline, timeout): jangan keluar.
      return false;
    }

    // Sesi berganti selama menunggu (misalnya pengguna menekan Keluar):
    // hasil refresh tidak boleh menghidupkan lagi sesi yang sudah dihapus.
    if (_sesi.refreshToken != refresh) return false;

    switch (res.statusCode) {
      case 200:
        final Object? body;
        try {
          body = jsonDecode(res.body);
        } on FormatException {
          return false;
        }
        if (body case {
          'access_token': final String access,
          'refresh_token': final String refreshBaru,
        }) {
          try {
            await _sesi.perbaruiToken(access, refreshBaru);
          } catch (_) {
            // Gagal menulis ke storage; token di memori sudah diperbarui.
          }
          return true;
        }
        return false;
      case 401 || 403:
        // Refresh ditolak: kedaluwarsa, palsu, atau akun dinonaktifkan.
        await _sesi.hapus();
        return false;
      default:
        // 5xx, 429, dan sejenisnya: server bermasalah, sesi tetap sah.
        return false;
    }
  }

  /// Memasang token sesi, kecuali pemanggil sudah mengisi header
  /// Authorization sendiri (misalnya saat membaca profil ketika login).
  /// Mengembalikan token yang dipasang, atau null.
  String? _pasangToken(http.BaseRequest request) {
    final token = _sesi.accessToken;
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

  /// Salinan [res] dengan badan [bytes] yang sudah dibaca ke memori.
  static http.StreamedResponse _dariBytes(
    http.StreamedResponse res,
    List<int> bytes,
  ) {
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
