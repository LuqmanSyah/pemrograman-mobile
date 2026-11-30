// Tugas pertemuan 10: auto-refresh, auto-logout, dan satu refresh untuk
// beberapa request yang gagal bersamaan.
import 'dart:async';
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pertemuan10/config/api_config.dart';
import 'package:pertemuan10/models/kegiatan.dart';
import 'package:pertemuan10/models/pengguna.dart';
import 'package:pertemuan10/services/api_client.dart';
import 'package:pertemuan10/services/api_exception.dart';
import 'package:pertemuan10/services/auth_api.dart';
import 'package:pertemuan10/services/kegiatan_api.dart';
import 'package:pertemuan10/services/laporan_api.dart';
import 'package:pertemuan10/services/token_storage.dart';
import 'package:pertemuan10/state/sesi.dart';

const base = 'http://server-uji:8000';
const budi = Pengguna(id: 1, nama: 'Budi', email: 'budi@contoh.id');

http.Response jsonRes(Object? body, int kode) => http.Response(
  jsonEncode(body),
  kode,
  headers: {'content-type': 'application/json'},
);

const laporanKosong = {
  'tanggal': '2026-10-06',
  'jumlah_kegiatan': 0,
  'selesai': 0,
  'pemasukan': 0,
  'pengeluaran': 0,
  'tabungan': 0,
  'pemasukan_selesai': 0,
  'pengeluaran_selesai': 0,
  'per_kategori': <Object>[],
};

/// Meniru TabungKu API: access token `akses-lama` sudah kedaluwarsa, dan
/// `POST /auth/refresh` dengan `refresh-lama` membalas pasangan token baru.
class ServerPalsu {
  /// Access token yang diterima endpoint data. Null: semua token ditolak.
  String? tokenSah;

  /// Badan 401 endpoint data, juga dipakai saat token salah.
  bool tolakSemua = false;

  int jumlahRefresh = 0;

  /// Catatan setiap request: "METHOD /path [token]".
  final log = <String>[];

  /// Badan setiap POST /kegiatan yang diterima.
  final badanPost = <String>[];

  /// Bila diisi, menggantikan perilaku bawaan /auth/refresh.
  Future<http.Response> Function()? saatRefresh;

  /// Jeda sebelum /auth/refresh membalas (untuk menguji request bersamaan).
  Duration jedaRefresh = Duration.zero;

  /// Menahan balasan GET /laporan/harian sampai Completer ini selesai.
  Completer<void>? tahanLaporan;

  late final client = MockClient(_tangani);

  Future<http.Response> _tangani(http.Request req) async {
    final auth = req.headers['Authorization']?.replaceFirst('Bearer ', '');
    log.add('${req.method} ${req.url.path} ${auth ?? '-'}');

    switch (req.url.path) {
      case '/auth/login':
        return jsonRes({'detail': 'Email atau password salah'}, 401);
      case '/auth/refresh':
        jumlahRefresh++;
        expect(auth, isNull, reason: 'refresh tidak membawa access token');
        if (saatRefresh != null) return saatRefresh!();
        await Future<void>.delayed(jedaRefresh);
        final body = jsonDecode(req.body) as Map<String, dynamic>;
        if (body['refresh_token'] != 'refresh-lama') {
          return jsonRes({
            'detail': 'Refresh token tidak valid atau sudah kedaluwarsa',
          }, 401);
        }
        tokenSah = 'akses-baru';
        return jsonRes({
          'access_token': 'akses-baru',
          'refresh_token': 'refresh-baru',
          'token_type': 'bearer',
        }, 200);
    }

    if (req.url.path == '/laporan/harian' && tahanLaporan != null) {
      await tahanLaporan!.future;
    }
    if (tolakSemua || auth == null || auth != tokenSah) {
      return jsonRes({
        'detail': 'Token tidak valid atau sudah kedaluwarsa',
      }, 401);
    }
    return switch ((req.method, req.url.path)) {
      ('GET', '/kegiatan') => jsonRes([], 200),
      ('POST', '/kegiatan') => () {
        badanPost.add(req.body);
        return jsonRes({
          ...jsonDecode(req.body) as Map<String, dynamic>,
          'id': 5,
          'created_at': '2026-10-06T08:00:00',
          'updated_at': '2026-10-06T08:00:00',
        }, 201);
      }(),
      ('GET', '/laporan/harian') => jsonRes(laporanKosong, 200),
      ('GET', '/laporan/rentang') => jsonRes([laporanKosong], 200),
      _ => jsonRes({'detail': 'Not Found'}, 404),
    };
  }

  /// Jumlah request ke [path] (tanpa menghitung /auth/refresh).
  int hitung(String path) => log.where((l) => l.contains(' $path ')).length;
}

void main() {
  late MemoryTokenStorage storage;
  late ServerPalsu server;

  /// Sesi login dengan access token yang (menurut server) sudah kedaluwarsa.
  Future<void> loginDengan({String? refresh = 'refresh-lama'}) =>
      simpanSesi('akses-lama', budi, refresh: refresh);

  setUp(() async {
    apiUrl.value = base;
    storage = MemoryTokenStorage();
    penyimpanToken = storage;
    await hapusSesi();
    server = ServerPalsu();
  });

  KegiatanApi kegiatanApi() => KegiatanApi(client: ApiClient(server.client));

  group('Auto-refresh', () {
    test(
      '401: refresh, simpan token baru, lalu ulangi request sekali',
      () async {
        await loginDengan();

        expect(await kegiatanApi().daftar(), isEmpty);

        expect(server.log, [
          'GET /kegiatan akses-lama',
          'POST /auth/refresh -',
          'GET /kegiatan akses-baru',
        ]);
        expect(accessToken, 'akses-baru');
        expect(refreshToken, 'refresh-baru');
        expect(storage.isi[kunciAccessToken], 'akses-baru');
        expect(storage.isi[kunciRefreshToken], 'refresh-baru');
        expect(pengguna.value?.email, 'budi@contoh.id');
        expect(ApiClient.sedangRefresh, isFalse);
      },
    );

    test('POST diulang dengan badan yang sama', () async {
      await loginDengan();
      final baru = await kegiatanApi().tambah(
        Kegiatan(
          judul: 'Makan siang',
          tanggal: '2026-10-06',
          tipe: TipeKeuangan.pengeluaran,
          nominal: 15000,
          kategori: 'Makan',
        ),
      );
      expect(baru.id, 5);
      expect(server.hitung('/kegiatan'), 2);
      expect(
        server.badanPost,
        hasLength(1),
      ); // hanya percobaan kedua yang lolos
      final terakhir = server.log.last;
      expect(terakhir, 'POST /kegiatan akses-baru');
      expect(jsonDecode(server.badanPost.single), {
        'judul': 'Makan siang',
        'tanggal': '2026-10-06',
        'selesai': false,
        'tipe': 'pengeluaran',
        'nominal': 15000,
        'kategori': 'Makan',
      });
    });

    test(
      'tetap 401 setelah refresh: tidak diulang lagi (tanpa loop)',
      () async {
        await loginDengan();
        server.tolakSemua = true;

        await expectLater(
          kegiatanApi().daftar(),
          throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 401)),
        );
        expect(server.hitung('/kegiatan'), 2);
        expect(server.jumlahRefresh, 1);
        // Refresh berhasil, jadi sesi tidak dihapus.
        expect(pengguna.value, isNotNull);
      },
    );

    test('tanpa sesi (belum login): 401 tidak memicu refresh', () async {
      await expectLater(
        kegiatanApi().daftar(),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 401)),
      );
      expect(server.jumlahRefresh, 0);
    });
  });

  group('Auto-logout', () {
    test('refresh ditolak (401): hapusSesi, kembali ke Login', () async {
      await loginDengan(refresh: 'refresh-kedaluwarsa');

      await expectLater(
        kegiatanApi().daftar(),
        throwsA(
          isA<ApiException>()
              .having((e) => e.kode, 'kode', 401)
              .having(
                (e) => e.pesan,
                'pesan',
                'Token tidak valid atau sudah kedaluwarsa',
              ),
        ),
      );
      expect(server.jumlahRefresh, 1);
      expect(server.hitung('/kegiatan'), 1); // tidak diulang
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
      expect(refreshToken, isNull);
      expect(storage.isi, isEmpty);
    });

    test('akun dinonaktifkan (403 saat refresh): hapusSesi', () async {
      await loginDengan();
      server.saatRefresh = () async =>
          jsonRes({'detail': 'Akun dinonaktifkan oleh admin'}, 403);

      await expectLater(kegiatanApi().daftar(), throwsA(isA<ApiException>()));
      expect(pengguna.value, isNull);
      expect(storage.isi, isEmpty);
    });

    test('tidak ada refresh token: hapusSesi tanpa memanggil server', () async {
      await loginDengan(refresh: null);

      await expectLater(kegiatanApi().daftar(), throwsA(isA<ApiException>()));
      expect(server.jumlahRefresh, 0);
      expect(pengguna.value, isNull);
    });

    test('keluar saat refresh berjalan: token hasil refresh dibuang', () async {
      await loginDengan();
      server.saatRefresh = () async {
        await hapusSesi(); // pengguna menekan Keluar selagi menunggu
        return jsonRes({
          'access_token': 'akses-baru',
          'refresh_token': 'refresh-baru',
        }, 200);
      };

      await expectLater(kegiatanApi().daftar(), throwsA(isA<ApiException>()));
      expect(accessToken, isNull);
      expect(pengguna.value, isNull);
      expect(storage.isi, isEmpty);
    });
  });

  group('Server tidak dapat dihubungi saat refresh: jangan logout', () {
    Future<void> cekSesiUtuh() async {
      expect(pengguna.value?.email, 'budi@contoh.id');
      expect(accessToken, 'akses-lama');
      expect(refreshToken, 'refresh-lama');
      expect(storage.isi[kunciAccessToken], 'akses-lama');
      expect(storage.isi[kunciRefreshToken], 'refresh-lama');
    }

    test('galat jaringan', () async {
      await loginDengan();
      server.saatRefresh = () =>
          Future.error(http.ClientException('Connection refused'));

      await expectLater(
        kegiatanApi().daftar(),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 401)),
      );
      expect(server.hitung('/kegiatan'), 1);
      await cekSesiUtuh();
    });

    test('server galat 500', () async {
      await loginDengan();
      server.saatRefresh = () async =>
          http.Response('Internal Server Error', 500);

      await expectLater(kegiatanApi().daftar(), throwsA(isA<ApiException>()));
      await cekSesiUtuh();
    });

    test('balasan 200 yang bukan pasangan token', () async {
      await loginDengan();
      server.saatRefresh = () async => jsonRes({'pesan': 'aneh'}, 200);

      await expectLater(kegiatanApi().daftar(), throwsA(isA<ApiException>()));
      await cekSesiUtuh();
    });
  });

  group('Satu refresh untuk request bersamaan', () {
    test('tiga request halaman Laporan hanya memicu satu refresh', () async {
      await loginDengan();
      server.jedaRefresh = const Duration(milliseconds: 50);
      // Setiap layanan punya ApiClient sendiri; Future refresh-nya static.
      final laporanApi = LaporanApi(client: ApiClient(server.client));
      final laporanApi2 = LaporanApi(client: ApiClient(server.client));

      final hasil = await Future.wait([
        kegiatanApi().daftar(),
        laporanApi.harian('2026-10-06'),
        laporanApi2.rentang('2026-10-06', '2026-10-06'),
      ]);

      expect(hasil, hasLength(3));
      expect(server.jumlahRefresh, 1);
      for (final path in ['/kegiatan', '/laporan/harian', '/laporan/rentang']) {
        expect(server.log, contains('GET $path akses-lama'));
        expect(server.log, contains('GET $path akses-baru'));
      }
      expect(ApiClient.sedangRefresh, isFalse);
    });

    test('401 yang tiba setelah refresh selesai langsung diulang', () async {
      await loginDengan();
      server.tahanLaporan = Completer<void>();
      final laporanApi = LaporanApi(client: ApiClient(server.client));

      // Request laporan dikirim dengan token lama, tetapi balasannya ditahan.
      final laporan = laporanApi.harian('2026-10-06');
      await Future<void>.delayed(Duration.zero);
      // Request lain mendapat 401 lebih dulu dan menyelesaikan refresh.
      await kegiatanApi().daftar();
      expect(server.jumlahRefresh, 1);

      // Baru sekarang 401 untuk laporan tiba.
      server.tahanLaporan!.complete();
      expect((await laporan).tanggal, '2026-10-06');
      expect(server.jumlahRefresh, 1); // tidak ada refresh kedua
      expect(server.log.last, 'GET /laporan/harian akses-baru');
    });
  });

  test('401 dari /auth/login tidak memicu refresh', () async {
    // Sesi lama masih ada sehingga ApiClient memasang token ke request login.
    await loginDengan();
    final api = AuthApi(client: ApiClient(server.client));

    await expectLater(
      api.masuk('budi@contoh.id', 'salah'),
      throwsA(
        isA<ApiException>().having(
          (e) => e.pesan,
          'pesan',
          'Email atau password salah',
        ),
      ),
    );
    expect(server.jumlahRefresh, 0);
    expect(server.log, hasLength(1));
    expect(pengguna.value, isNotNull); // login gagal tidak mengubah sesi
  });
}
