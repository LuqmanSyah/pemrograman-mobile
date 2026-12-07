// Lapisan GraphQL: GraphqlClient, KegiatanGql, LaporanGql, BerandaGql.
// Server ditiru MockClient; dokumen query dicocokkan dengan nama operasinya.
import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:pertemuan10/config/api_config.dart';
import 'package:pertemuan10/models/kegiatan.dart';
import 'package:pertemuan10/models/pengguna.dart';
import 'package:pertemuan10/services/api_client.dart';
import 'package:pertemuan10/services/api_exception.dart';
import 'package:pertemuan10/services/beranda_gql.dart';
import 'package:pertemuan10/services/graphql_client.dart';
import 'package:pertemuan10/services/kegiatan_api.dart';
import 'package:pertemuan10/services/kegiatan_gql.dart';
import 'package:pertemuan10/services/laporan_api.dart';
import 'package:pertemuan10/services/laporan_gql.dart';
import 'package:pertemuan10/services/token_storage.dart';
import 'package:pertemuan10/state/sesi.dart';

const base = 'http://server-uji:8000';

const jsonKegiatan = {
  'id': 1,
  'judul': 'Makan siang',
  'tanggal': '2026-10-06',
  'selesai': true,
  'tipe': 'pengeluaran',
  'nominal': 15000,
  'kategori': 'Makan',
};

const jsonLaporan = {
  'tanggal': '2026-10-06',
  'jumlah_kegiatan': 4,
  'selesai': 2,
  'pemasukan': 50000,
  'pengeluaran': 25000,
  'pemasukan_selesai': 0,
  'pengeluaran_selesai': 25000,
  'per_kategori': [
    {'kategori': 'Makan', 'total': 15000},
    {'kategori': 'Transport', 'total': 10000},
  ],
};

http.Response jsonRes(Object? body, [int kode = 200]) => http.Response(
  jsonEncode(body),
  kode,
  headers: {'content-type': 'application/json'},
);

/// Satu request GraphQL yang diterima server palsu.
typedef Permintaan = ({String operasi, Map<String, dynamic> variabel});

/// Server palsu: [balas] menerima nama operasi (misalnya `TambahKegiatan`)
/// dan variabelnya, lalu mengembalikan respons.
class ServerGql {
  ServerGql(this.balas);

  final http.Response Function(Permintaan p) balas;
  final diterima = <Permintaan>[];

  /// [diterima] sebagai teks "Operasi {variabel}". Record berisi Map tidak
  /// dapat dibandingkan dengan `==`, karena Map dibandingkan identitasnya.
  List<String> get log => [
    for (final p in diterima) '${p.operasi} ${jsonEncode(p.variabel)}',
  ];

  late final client = MockClient((req) async {
    expect(req.method, 'POST');
    expect(req.url.toString(), '$base/graphql');
    expect(req.headers['Content-Type'], startsWith('application/json'));
    final body = jsonDecode(req.body) as Map<String, dynamic>;
    final query = body['query'] as String;
    final operasi = RegExp(r'(?:query|mutation) (\w+)').firstMatch(query)![1]!;
    final p = (
      operasi: operasi,
      variabel: body['variables'] as Map<String, dynamic>,
    );
    diterima.add(p);
    return balas(p);
  });
}

Map<String, Object?> galat(String pesan, String kode, [Object? detail]) => {
  'data': null,
  'errors': [
    {
      'message': pesan,
      'path': ['x'],
      'extensions': {'code': kode, 'detail': ?detail},
    },
  ],
};

void main() {
  setUp(() => apiUrl.value = base);

  group('GraphqlClient', () {
    test('mengirim query dan variables, mengembalikan isi data', () async {
      late Map<String, dynamic> badan;
      final client = MockClient((req) async {
        badan = jsonDecode(req.body) as Map<String, dynamic>;
        return jsonRes({
          'data': {
            'me': {'nama': 'Budi'},
          },
        });
      });
      final data = await GraphqlClient(client: client)
          .jalankan(r'query Saya($x: Int) { me { nama } }', {'x': 1});
      expect(data, {
        'me': {'nama': 'Budi'},
      });
      expect(badan, {
        'query': r'query Saya($x: Int) { me { nama } }',
        'variables': {'x': 1},
      });
    });

    final kasus = <String, (Map<String, Object?>, int?, String)>{
      'NOT_FOUND -> 404': (
        galat('Kegiatan tidak ditemukan', 'NOT_FOUND'),
        404,
        'Kegiatan tidak ditemukan',
      ),
      'BAD_USER_INPUT dengan detail Pydantic -> 422, pesan dirapikan': (
        galat('Value error, a; Value error, b', 'BAD_USER_INPUT', [
          {'msg': 'Value error, judul wajib diisi'},
          {'msg': 'Value error, nominal wajib lebih dari 0'},
        ]),
        422,
        'judul wajib diisi\nnominal wajib lebih dari 0',
      ),
      'BAD_USER_INPUT tanpa detail -> 400': (
        galat('Rentang maksimal 31 hari', 'BAD_USER_INPUT'),
        400,
        'Rentang maksimal 31 hari',
      ),
      'UNAUTHENTICATED -> 401': (
        galat('Belum login', 'UNAUTHENTICATED'),
        401,
        'Belum login',
      ),
      'INTERNAL_SERVER_ERROR -> 500': (
        galat('Terjadi kesalahan di server', 'INTERNAL_SERVER_ERROR'),
        500,
        'Terjadi kesalahan di server',
      ),
      'galat query (salah ketik field) -> kode null': (
        {
          'data': null,
          'errors': [
            {'message': "Cannot query field 'x' on type 'Query'."},
          ],
        },
        null,
        "Cannot query field 'x' on type 'Query'.",
      ),
    };
    kasus.forEach((nama, k) {
      final (body, kode, pesan) = k;
      test('errors: $nama', () async {
        final gql = GraphqlClient(
          client: MockClient((_) async => jsonRes(body)),
        );
        await expectLater(
          gql.jalankan('{ x }'),
          throwsA(
            isA<GraphqlException>()
                .having((e) => e.kode, 'kode', kode)
                .having((e) => e.pesan, 'pesan', pesan)
                .having((e) => pesanGalat(e), 'pesanGalat', pesan),
          ),
        );
      });
    });

    test('HTTP 401 dibaca seperti REST (bukan GraphqlException)', () async {
      final gql = GraphqlClient(
        client: MockClient(
          (_) async => jsonRes({'detail': 'Token tidak valid'}, 401),
        ),
      );
      await expectLater(
        gql.jalankan('{ me { id } }'),
        throwsA(
          isA<ApiException>()
              .having((e) => e, 'tipe', isNot(isA<GraphqlException>()))
              .having((e) => e.kode, 'kode', 401)
              .having((e) => e.pesan, 'pesan', 'Token tidak valid'),
        ),
      );
    });

    test('badan bukan JSON atau tanpa data -> ApiException', () async {
      for (final body in ['<html>502</html>', '{"data": null}']) {
        final gql = GraphqlClient(
          client: MockClient((_) async => http.Response(body, 200)),
        );
        await expectLater(gql.jalankan('{ x }'), throwsA(isA<ApiException>()));
      }
    });
  });

  group('KegiatanGql', () {
    test('dapat dipakai di tempat KegiatanApi', () {
      expect(KegiatanGql(), isA<KegiatanApi>());
      expect(LaporanGql(), isA<LaporanApi>());
    });

    test('daftar: variabel tanggal, hasil sama dengan fromJson', () async {
      final server = ServerGql(
        (_) => jsonRes({
          'data': {
            'kegiatan': {
              'items': [jsonKegiatan],
            },
          },
        }),
      );
      final hasil = await KegiatanGql(client: server.client)
          .daftar(tanggal: '2026-10-06');
      expect(hasil.single.toMap(), Kegiatan.fromJson(jsonKegiatan).toMap());
      expect(server.log, ['DaftarKegiatan {"tanggal":"2026-10-06"}']);
    });

    test('tambah mengirim toJson sebagai data', () async {
      final server = ServerGql(
        (p) => jsonRes({
          'data': {
            'tambah_kegiatan': {...p.variabel['data'] as Map, 'id': 9},
          },
        }),
      );
      final k = Kegiatan(
        judul: 'Uang saku',
        tanggal: '2026-10-06',
        tipe: TipeKeuangan.pemasukan,
        nominal: 50000,
      );
      final baru = await KegiatanGql(client: server.client).tambah(k);
      expect(baru.id, 9);
      expect(server.diterima.single.operasi, 'TambahKegiatan');
      expect(server.diterima.single.variabel, {'data': k.toJson()});
    });

    test(
      'ubah memakai ganti_kegiatan; tanpa id ditolak sebelum request',
      () async {
        final server = ServerGql(
          (p) => jsonRes({
            'data': {
              'ganti_kegiatan': {
                ...p.variabel['data'] as Map,
                'id': p.variabel['id'],
              },
            },
          }),
        );
        final api = KegiatanGql(client: server.client);
        final k = Kegiatan.fromJson({...jsonKegiatan, 'judul': 'Makan malam'});
        expect((await api.ubah(k)).judul, 'Makan malam');
        expect(server.diterima.single.variabel['id'], 1);

        expect(
          () => api.ubah(Kegiatan(judul: 'x', tanggal: '2026-10-06')),
          throwsArgumentError,
        );
        expect(server.diterima, hasLength(1));
      },
    );

    test('setSelesai dan hapus', () async {
      final server = ServerGql(
        (p) => jsonRes({
          'data': switch (p.operasi) {
            'SetSelesai' => {
              'ubah_kegiatan': {
                ...jsonKegiatan,
                'selesai': p.variabel['selesai'],
              },
            },
            _ => {'hapus_kegiatan': true},
          },
        }),
      );
      final api = KegiatanGql(client: server.client);
      expect((await api.setSelesai(1, false)).selesai, isFalse);
      await api.hapus(1);
      expect(server.log, [
        'SetSelesai {"id":1,"selesai":false}',
        'HapusKegiatan {"id":1}',
      ]);
    });

    test('milik orang lain: ApiException kode 404 seperti REST', () async {
      final server = ServerGql(
        (_) => jsonRes(galat('Kegiatan tidak ditemukan', 'NOT_FOUND')),
      );
      await expectLater(
        KegiatanGql(client: server.client).hapus(99),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 404)),
      );
    });
  });

  group('LaporanGql', () {
    test('harian: urutan per_kategori dipertahankan', () async {
      final server = ServerGql(
        (_) => jsonRes({
          'data': {'laporan_harian': jsonLaporan},
        }),
      );
      final l = await LaporanGql(client: server.client).harian('2026-10-06');
      expect(l.ringkasan.tabungan, 25000);
      expect(l.ringkasan.keluarSelesai, 25000);
      expect(l.perKategori.keys, ['Makan', 'Transport']);
      expect(server.diterima.single.variabel, {'tanggal': '2026-10-06'});
    });

    test('rentang: map tanggal -> Ringkasan', () async {
      final server = ServerGql(
        (_) => jsonRes({
          'data': {
            'laporan_rentang': [
              {...jsonLaporan, 'tanggal': '2026-10-05', 'jumlah_kegiatan': 0},
              jsonLaporan,
            ],
          },
        }),
      );
      final r = await LaporanGql(client: server.client)
          .rentang('2026-10-05', '2026-10-06');
      expect(r.keys, ['2026-10-05', '2026-10-06']);
      expect(r['2026-10-06']!.jumlah, 4);
      expect(server.diterima.single.variabel, {
        'mulai': '2026-10-05',
        'sampai': '2026-10-06',
      });
    });

    test('rentang tidak valid: kode 400', () async {
      final server = ServerGql(
        (_) => jsonRes(galat('Rentang maksimal 31 hari', 'BAD_USER_INPUT')),
      );
      await expectLater(
        LaporanGql(client: server.client).rentang('2026-10-01', '2026-11-01'),
        throwsA(isA<ApiException>().having((e) => e.kode, 'kode', 400)),
      );
    });
  });

  test('BerandaGql: kegiatan dan laporan dalam satu request', () async {
    final server = ServerGql(
      (_) => jsonRes({
        'data': {
          'kegiatan': {
            'items': [jsonKegiatan],
          },
          'laporan_harian': jsonLaporan,
        },
      }),
    );
    final b = await BerandaGql(client: server.client).muat('2026-10-06');
    expect(b.kegiatan.single.judul, 'Makan siang');
    expect(b.laporan.ringkasan.jumlah, 4);
    expect(server.diterima, hasLength(1));
  });

  group('Lewat ApiClient', () {
    setUp(() async {
      penyimpanToken = MemoryTokenStorage();
      await hapusSesi();
    });

    test('token kedaluwarsa: refresh lalu POST /graphql diulang', () async {
      await simpanSesi(
        'akses-lama',
        const Pengguna(id: 1, nama: 'Budi', email: 'budi@contoh.id'),
        refresh: 'refresh-lama',
      );
      final log = <String>[];
      final badan = <String>[];
      final server = MockClient((req) async {
        final token = req.headers['Authorization'] ?? '-';
        log.add('${req.url.path} $token');
        if (req.url.path == '/auth/refresh') {
          return jsonRes({
            'access_token': 'akses-baru',
            'refresh_token': 'refresh-baru',
          });
        }
        badan.add(req.body);
        if (token != 'Bearer akses-baru') {
          return jsonRes({'detail': 'Token tidak valid'}, 401);
        }
        return jsonRes({
          'data': {'hapus_kegiatan': true},
        });
      });

      await KegiatanGql(client: ApiClient(server)).hapus(3);

      expect(log, [
        '/graphql Bearer akses-lama',
        '/auth/refresh -',
        '/graphql Bearer akses-baru',
      ]);
      expect(badan[1], badan[0], reason: 'badan GraphQL dikirim ulang utuh');
      expect(accessToken, 'akses-baru');
    });
  });
}
