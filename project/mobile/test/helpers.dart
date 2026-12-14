import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:flutter/widgets.dart';
import 'package:provider/provider.dart';
import 'package:pos/app.dart';
import 'package:pos/data/repositories/auth_repository.dart';
import 'package:pos/data/repositories/prediksi_repository.dart';
import 'package:pos/data/repositories/produk_repository.dart';
import 'package:pos/data/repositories/transaksi_repository.dart';
import 'package:pos/data/services/api_client.dart';
import 'package:pos/data/services/auth_service.dart';
import 'package:pos/data/services/graphql_client.dart';
import 'package:pos/data/services/prediksi_service.dart';
import 'package:pos/data/services/produk_service.dart';
import 'package:pos/data/services/transaksi_service.dart';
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

  // ----- Katalog dan transaksi (M4) -----

  final kategori = <Map<String, Object?>>[
    {'id': 1, 'nama': 'Roti', 'urutan': 1},
    {'id': 2, 'nama': 'Pastri', 'urutan': 2},
    {'id': 3, 'nama': 'Minuman', 'urutan': 3},
  ];

  /// Produk aktif; ubah isinya untuk meniru perubahan dari panel.
  final produk = <Map<String, Object?>>[
    produkUji(1, 'Baguette Tradisional', 1, 22000, 18),
    produkUji(2, 'Croissant', 2, 15000, 24),
    produkUji(3, 'Pain au Chocolat', 2, 18000, 12),
    produkUji(4, 'Banette', 1, 20000, 0),
  ];

  /// Transaksi tersimpan (struk lengkap), urut dibuat.
  final transaksi = <Map<String, Object?>>[];

  /// Idempotency-Key -> id transaksi.
  final kunciDipakai = <String, int>{};

  /// Kunci idempoten setiap POST /transaksi yang diterima.
  final kunciDiterima = <String>[];

  /// Bila diisi, dipanggil setelah transaksi tersimpan dan sebelum dibalas;
  /// melempar galat meniru respons yang hilang di jaringan.
  void Function()? setelahTransaksiTersimpan;

  /// Waktu transaksi berikutnya.
  DateTime Function() jam = DateTime.now;

  // ----- GraphQL (M5) -----

  /// Isi `data.dashboard` untuk query Dashboard.
  Map<String, Object?> dashboard = dashboardUji();

  /// Rekomendasi per tanggal ISO untuk `rekomendasiProduksi`.
  final rekomendasi = <String, List<Map<String, Object?>>>{};

  /// Isi `daftarPrediksi`.
  List<Map<String, Object?>> daftarPrediksi = [];

  /// Isi `prediksi(produkId:)` per id produk.
  final grafik = <int, Map<String, Object?>>{};

  /// Isi `produkBerisikoHabis`.
  List<Map<String, Object?>> risiko = [];

  /// Bila diisi, menggantikan perilaku bawaan /graphql.
  Future<http.Response> Function(String query)? saatGraphql;

  /// Badan setiap query GraphQL yang diterima.
  final queryGraphql = <Map<String, dynamic>>[];

  Future<http.Response> _graphql(http.Request req, String email) async {
    final badan = jsonDecode(req.body) as Map<String, dynamic>;
    queryGraphql.add(badan);
    final q = badan['query'] as String;
    final v = (badan['variables'] as Map?) ?? const {};
    if (saatGraphql case final f?) return f(q);
    if (_profil(email)['peran'] != 'pemilik') {
      return jsonRes({
        'data': null,
        'errors': [
          {
            'message': 'Akses hanya untuk peran: pemilik',
            'extensions': {'code': 'FORBIDDEN'},
          },
        ],
      }, 200);
    }
    final data = <String, Object?>{};
    if (q.contains('dashboard {')) data['dashboard'] = dashboard;
    if (q.contains('rekomendasiProduksi')) {
      data['modelAktif'] = {'versi': 'v3'};
      data['pengaturan'] = {'faktorPengaman': 0.5};
      data['rekomendasiProduksi'] = rekomendasi[v['tanggal']] ?? [];
    }
    if (q.contains('daftarPrediksi')) data['daftarPrediksi'] = daftarPrediksi;
    if (q.contains('prediksi(produkId')) {
      final g = grafik[v['id']];
      if (g == null) {
        return jsonRes({
          'data': null,
          'errors': [
            {
              'message': 'Produk tidak ditemukan',
              'extensions': {'code': 'NOT_FOUND'},
            },
          ],
        }, 200);
      }
      data['prediksi'] = g;
    }
    if (q.contains('produkBerisikoHabis')) data['produkBerisikoHabis'] = risiko;
    return jsonRes({'data': data}, 200);
  }

  Map<String, Object?>? _produk(int id) =>
      produk.where((p) => p['id'] == id).firstOrNull;

  Map<String, Object?> _profil(String email) => akun[email]!.profil;

  http.Response _buatTransaksi(http.Request req, String email) {
    final kunci = req.headers['Idempotency-Key'];
    if (kunci == null) return jsonRes({'detail': 'Field required'}, 422);
    kunciDiterima.add(kunci);
    if (kunciDipakai[kunci] case final id?) {
      return jsonRes(transaksi.firstWhere((t) => t['id'] == id), 200);
    }
    final badan = jsonDecode(req.body) as Map<String, dynamic>;
    final pesanan = <int, int>{};
    for (final i in badan['item'] as List) {
      final id = i['produk_id'] as int;
      pesanan[id] = (pesanan[id] ?? 0) + (i['jumlah'] as int);
    }
    final kurang = <Map<String, Object?>>[];
    for (final MapEntry(:key, :value) in pesanan.entries) {
      final p = _produk(key);
      final stok = (p?['stok'] as int?) ?? 0;
      if (stok < value) {
        kurang.add({
          'produk_id': key,
          'nama': p?['nama'] ?? 'Produk #$key',
          'stok': stok,
          'diminta': value,
        });
      }
    }
    if (kurang.isNotEmpty) {
      final daftar = kurang
          .map(
            (k) =>
                '${k['nama']} (${k['stok'] == 0 ? 'habis' : 'tersisa ${k['stok']}'})',
          )
          .join(', ');
      return jsonRes({
        'detail': {'pesan': 'Stok tidak cukup: $daftar', 'produk': kurang},
      }, 409);
    }
    final item = [
      for (final MapEntry(:key, :value) in pesanan.entries)
        {
          'produk_id': key,
          'nama': _produk(key)!['nama'],
          'jumlah': value,
          'harga': _produk(key)!['harga'],
          'subtotal': (_produk(key)!['harga'] as int) * value,
        },
    ];
    final total = item.fold<int>(0, (n, i) => n + (i['subtotal'] as int));
    final uang = badan['uang_diterima'] as int;
    if (uang < total) {
      return jsonRes({
        'detail': 'Uang diterima kurang dari total belanja',
      }, 400);
    }
    for (final MapEntry(:key, :value) in pesanan.entries) {
      final p = _produk(key)!;
      p['stok'] = (p['stok'] as int) - value;
    }
    final id = 41 + transaksi.length;
    final waktu = jam();
    final profil = _profil(email);
    final struk = <String, Object?>{
      'id': id,
      'nomor': 'TRX-20261213-${id.toString().padLeft(4, '0')}',
      'waktu': waktu.toIso8601String().split('.').first,
      'kasir': {'id': profil['id'], 'nama': profil['nama']},
      'metode': 'tunai',
      'status': 'lunas',
      'item': item,
      'total': total,
      'uang_diterima': uang,
      'kembalian': uang - total,
      'pembayaran': null,
    };
    transaksi.add(struk);
    kunciDipakai[kunci] = id;
    setelahTransaksiTersimpan?.call();
    return jsonRes(struk, 201);
  }

  http.Response _riwayat(http.Request req, String email) {
    final profil = _profil(email);
    final tanggal = req.url.queryParameters['tanggal'];
    final kasirId = int.tryParse(req.url.queryParameters['kasir_id'] ?? '');
    final hasil = transaksi.reversed.where((t) {
      final kasir = (t['kasir'] as Map)['id'];
      if (tanggal != null && !(t['waktu'] as String).startsWith(tanggal)) {
        return false;
      }
      if (profil['peran'] == 'kasir') return kasir == profil['id'];
      return kasirId == null || kasir == kasirId;
    });
    return jsonRes([
      for (final t in hasil)
        {
          for (final k in [
            'id',
            'nomor',
            'waktu',
            'kasir',
            'total',
            'metode',
            'status',
          ])
            k: t[k],
        },
    ], 200);
  }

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
      case '/kategori' || '/produk' || '/stok' || '/transaksi':
        final email = tokenSah[token];
        if (email == null) {
          return jsonRes({'detail': 'Token tidak valid'}, 401);
        }
        return switch ((req.method, req.url.path)) {
          ('GET', '/kategori') => jsonRes(kategori, 200),
          ('GET', '/produk') => jsonRes([
            for (final p in produk) {...p}..remove('kategori'),
          ], 200),
          ('GET', '/stok') => jsonRes([
            for (final p in [
              ...produk,
            ]..sort((a, b) => (a['stok'] as int).compareTo(b['stok'] as int)))
              {
                'id': p['id'],
                'nama': p['nama'],
                'kategori': kategori.firstWhere(
                  (k) => k['id'] == p['kategori_id'],
                )['nama'],
                'stok': p['stok'],
              },
          ], 200),
          ('POST', '/transaksi') => _buatTransaksi(req, email),
          ('GET', '/transaksi') => _riwayat(req, email),
          _ => jsonRes({'detail': 'Method Not Allowed'}, 405),
        };
      case final path when path.startsWith('/transaksi/'):
        final email = tokenSah[token];
        if (email == null) {
          return jsonRes({'detail': 'Token tidak valid'}, 401);
        }
        final id = int.parse(path.split('/').last);
        final t = transaksi.where((t) => t['id'] == id).firstOrNull;
        final profil = _profil(email);
        if (t == null ||
            (profil['peran'] == 'kasir' &&
                (t['kasir'] as Map)['id'] != profil['id'])) {
          return jsonRes({'detail': 'Transaksi tidak ditemukan'}, 404);
        }
        return jsonRes(t, 200);
      case '/graphql':
        final email = tokenSah[token];
        if (token != null && email == null) {
          return jsonRes({'detail': 'Token tidak valid'}, 401);
        }
        if (email == null) {
          return jsonRes({
            'data': null,
            'errors': [
              {
                'message': 'Belum login',
                'extensions': {'code': 'UNAUTHENTICATED'},
              },
            ],
          }, 200);
        }
        return _graphql(req, email);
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
    produk = ProdukRepository(ProdukService(api));
    transaksi = TransaksiRepository(TransaksiService(api));
    prediksi = PrediksiRepository(PrediksiService(GraphqlClient(api)));
  }

  final ServerPalsu server;
  final MemoryTokenStorage storage;
  late final SesiStore sesi;
  late final ApiClient api;
  late final AuthRepository auth;
  late final ProdukRepository produk;
  late final TransaksiRepository transaksi;
  late final PrediksiRepository prediksi;

  /// Login langsung tanpa layar Login.
  Future<void> masuk([String email = 'rina@roti.test']) =>
      auth.masuk(email, server.akun[email]!.password);

  /// Aplikasi lengkap dengan dependensi seperti di main.dart.
  Widget aplikasi() => MultiProvider(
    providers: [
      ChangeNotifierProvider<AuthRepository>.value(value: auth),
      Provider<ProdukRepository>.value(value: produk),
      ChangeNotifierProvider<TransaksiRepository>.value(value: transaksi),
      Provider<PrediksiRepository>.value(value: prediksi),
    ],
    child: const PosApp(),
  );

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

Map<String, Object?> produkUji(
  int id,
  String nama,
  int kategoriId,
  int harga,
  int stok, {
  String? fotoUrl,
}) => {
  'id': id,
  'nama': nama,
  'kategori_id': kategoriId,
  'harga': harga,
  'stok': stok,
  'foto_url': fotoUrl,
};

Map<String, Object?> rekomendasiUji(
  int id,
  String nama,
  int jumlah, {
  int prediksi = 0,
  int pengaman = 0,
  int stokLayak = 0,
  String metode = 'model',
}) => {
  'produk': {'id': id, 'nama': nama},
  'prediksiBulat': prediksi == 0 ? jumlah : prediksi,
  'pengaman': pengaman,
  'stokLayakJual': stokLayak,
  'jumlah': jumlah,
  'metode': metode,
};

Map<String, Object?> risikoUji(int id, String nama, int stok, int perkiraan) =>
    {
      'produk': {'id': id, 'nama': nama},
      'stok': stok,
      'perkiraanTerjual': perkiraan,
      'selisih': stok - perkiraan,
    };

/// Dashboard contoh wireframe P01 (Minggu 13 Des 2026).
Map<String, Object?> dashboardUji() => {
  'tanggal': '2026-12-13',
  'omzet': 1284000,
  'jumlahTransaksi': 46,
  'jumlahNonTunai': 3,
  'dataSampai': '2026-12-13T09:41:00',
  'omzetHarian': [
    for (var i = 0; i < 7; i++)
      {
        'tanggal': '2026-12-${(7 + i).toString().padLeft(2, '0')}',
        'omzet': i == 2 ? 0 : 900000 + i * 50000,
      },
  ],
  'berisikoHabis': [risikoUji(3, 'Pain au Chocolat', 12, 15)],
  'rekomendasiBesok': [
    rekomendasiUji(2, 'Croissant', 62),
    rekomendasiUji(4, 'Banette', 11, metode: 'seasonal_naive'),
  ],
};
