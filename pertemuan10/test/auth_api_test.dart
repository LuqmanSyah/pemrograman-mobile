import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pertemuan10/config/api_config.dart';
import 'package:pertemuan10/models/pengguna.dart';
import 'package:pertemuan10/services/api_client.dart';
import 'package:pertemuan10/services/api_exception.dart';
import 'package:pertemuan10/services/auth_api.dart';
import 'package:pertemuan10/services/kegiatan_api.dart';
import 'package:pertemuan10/services/token_storage.dart';
import 'package:pertemuan10/state/sesi.dart';

const base = 'http://server-uji:8000';

const profilBudi = {
  'id': 1,
  'nama': 'Budi Santoso',
  'email': 'budi@contoh.id',
  'target_harian': 20000,
};

http.Response jsonRes(Object? body, int kode) => http.Response(
  jsonEncode(body),
  kode,
  headers: {'content-type': 'application/json'},
);

void main() {
  late MemoryTokenStorage storage;

  setUp(() async {
    apiUrl.value = base;
    storage = MemoryTokenStorage();
    penyimpanToken = storage;
    await hapusSesi();
  });

  group('Pengguna', () {
    test('fromJson membaca UserOut dan toJson bolak-balik', () {
      final p = Pengguna.fromJson(profilBudi);
      expect(p.id, 1);
      expect(p.nama, 'Budi Santoso');
      expect(p.email, 'budi@contoh.id');
      expect(p.targetHarian, 20000);
      expect(p.inisial, 'BS');
      expect(p.toJson(), profilBudi);
    });
  });

  group('AuthApi.masuk', () {
    test('mengirim form lalu menyimpan sesi', () async {
      final permintaan = <String>[];
      final api = AuthApi(
        client: MockClient((req) async {
          permintaan.add('${req.method} ${req.url.path}');
          if (req.url.path == '/auth/login') {
            expect(
              req.headers['content-type'],
              startsWith('application/x-www-form-urlencoded'),
            );
            expect(req.bodyFields, {
              'username': 'budi@contoh.id',
              'password': 'rahasia123',
            });
            return jsonRes({
              'access_token': 'akses-1',
              'refresh_token': 'refresh-1',
              'token_type': 'bearer',
            }, 200);
          }
          // Profil dibaca memakai token yang baru diterima.
          expect(req.headers['Authorization'], 'Bearer akses-1');
          return jsonRes(profilBudi, 200);
        }),
      );

      final p = await api.masuk('  budi@contoh.id ', 'rahasia123');

      expect(permintaan, ['POST /auth/login', 'GET /users/me']);
      expect(p.nama, 'Budi Santoso');
      expect(pengguna.value?.email, 'budi@contoh.id');
      expect(accessToken, 'akses-1');
      expect(refreshToken, 'refresh-1');
      expect(storage.isi[kunciAccessToken], 'akses-1');
      expect(storage.isi[kunciRefreshToken], 'refresh-1');
      expect(jsonDecode(storage.isi[kunciProfil]!), profilBudi);
    });

    test('login salah tidak menyimpan sesi', () async {
      var panggilProfil = 0;
      final api = AuthApi(
        client: MockClient((req) async {
          if (req.url.path == '/users/me') panggilProfil++;
          return jsonRes({'detail': 'Email atau password salah'}, 401);
        }),
      );

      await expectLater(
        api.masuk('budi@contoh.id', 'salah'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.kode, 'kode', 401)
              .having((e) => e.pesan, 'pesan', 'Email atau password salah'),
        ),
      );
      expect(panggilProfil, 0);
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
      expect(storage.isi, isEmpty);
    });

    test('akun nonaktif (403) tidak menyimpan sesi', () async {
      final api = AuthApi(
        client: MockClient(
          (_) async =>
              jsonRes({'detail': 'Akun dinonaktifkan oleh admin'}, 403),
        ),
      );
      await expectLater(
        api.masuk('budi@contoh.id', 'rahasia123'),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 403)),
      );
      expect(pengguna.value, isNull);
      expect(storage.isi, isEmpty);
    });
  });

  group('AuthApi.daftar', () {
    test('mengirim JSON dan tidak langsung menyimpan sesi', () async {
      final api = AuthApi(
        client: MockClient((req) async {
          expect(req.method, 'POST');
          expect(req.url.toString(), '$base/auth/register');
          expect(req.headers['Content-Type'], startsWith('application/json'));
          expect(jsonDecode(req.body), {
            'nama': 'Budi Santoso',
            'email': 'budi@contoh.id',
            'password': 'rahasia123',
          });
          return jsonRes(profilBudi, 201);
        }),
      );
      final p = await api.daftar(
        ' Budi Santoso ',
        'budi@contoh.id ',
        'rahasia123',
      );
      expect(p.id, 1);
      expect(pengguna.value, isNull);
    });

    test('409 email sudah terdaftar menjadi ApiException', () async {
      final api = AuthApi(
        client: MockClient(
          (_) async => jsonRes({'detail': 'Email sudah terdaftar'}, 409),
        ),
      );
      await expectLater(
        api.daftar('Budi', 'budi@contoh.id', 'rahasia123'),
        throwsA(
          isA<ApiException>().having(
            (e) => e.pesan,
            'pesan',
            'Email sudah terdaftar',
          ),
        ),
      );
    });
  });

  group('Sesi', () {
    test('dipulihkan dari storage saat aplikasi dibuka', () async {
      penyimpanToken = MemoryTokenStorage({
        kunciAccessToken: 'akses-lama',
        kunciRefreshToken: 'refresh-lama',
        kunciProfil: jsonEncode(profilBudi),
      });
      await muatSesi();
      expect(pengguna.value?.nama, 'Budi Santoso');
      expect(accessToken, 'akses-lama');
      expect(refreshToken, 'refresh-lama');
    });

    test('storage kosong berarti belum login', () async {
      await muatSesi();
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
    });

    test('profil rusak di storage: sesi dihapus, tidak crash', () async {
      final rusak = MemoryTokenStorage({
        kunciAccessToken: 'akses',
        kunciProfil: '{bukan json',
      });
      penyimpanToken = rusak;
      await muatSesi();
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
      expect(rusak.isi, isEmpty);
    });

    test('hapusSesi mengosongkan memori dan storage', () async {
      await simpanSesi(
        'akses',
        Pengguna.fromJson(profilBudi),
        refresh: 'refresh',
      );
      expect(storage.isi, hasLength(3));

      await hapusSesi();
      expect(pengguna.value, isNull);
      expect(accessToken, isNull);
      expect(refreshToken, isNull);
      expect(storage.isi, isEmpty);
    });

    test('simpanSesi membuang sisa sesi akun sebelumnya', () async {
      penyimpanToken = MemoryTokenStorage({
        kunciRefreshToken: 'refresh-akun-lama',
      });
      await simpanSesi('akses-baru', Pengguna.fromJson(profilBudi));
      expect(refreshToken, isNull);
      expect(await penyimpanToken.baca(kunciRefreshToken), isNull);
    });
  });

  group('ApiClient menambah header', () {
    test('Authorization: Bearer <accessToken> saat sudah login', () async {
      await simpanSesi('akses-1', Pengguna.fromJson(profilBudi));
      final api = KegiatanApi(
        client: ApiClient(
          MockClient((req) async {
            expect(req.headers['Authorization'], 'Bearer akses-1');
            return jsonRes([], 200);
          }),
        ),
      );
      expect(await api.daftar(), isEmpty);
    });

    test('tanpa header saat belum login', () async {
      final api = KegiatanApi(
        client: ApiClient(
          MockClient((req) async {
            expect(req.headers.containsKey('Authorization'), isFalse);
            return jsonRes({'detail': 'Not authenticated'}, 401);
          }),
        ),
      );
      await expectLater(
        api.daftar(),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 401)),
      );
    });

    test('tidak menimpa header Authorization yang diisi pemanggil', () async {
      await simpanSesi('akses-sesi', Pengguna.fromJson(profilBudi));
      final api = AuthApi(
        client: ApiClient(
          MockClient((req) async {
            expect(req.headers['Authorization'], 'Bearer token-khusus');
            return jsonRes(profilBudi, 200);
          }),
        ),
      );
      await api.profil('token-khusus');
    });
  });
}
