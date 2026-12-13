import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:pos/data/services/api_exception.dart';
import 'package:pos/data/services/sesi_store.dart';

import '../helpers.dart';

void main() {
  late ServerPalsu server;
  late Tumpukan t;

  setUp(() async {
    server = ServerPalsu();
    t = Tumpukan(
      server: server,
      storageAwal: Tumpukan.storageSesi(server, profilRina),
    );
    await t.auth.pulihkanSesi();
  });

  Future<http.Response> profil() => t.api.get(t.api.uri('/users/me'));

  test('memasang header Authorization dari sesi', () async {
    final res = await profil();
    expect(res.statusCode, 200);
    expect(server.log.single, 'GET /users/me akses-1');
  });

  test('401 memicu refresh lalu request diulang dengan token baru', () async {
    server.kedaluwarsakanAccess();

    final res = await profil();

    expect(res.statusCode, 200);
    expect(server.jumlahRefresh, 1);
    expect(server.log.last, 'GET /users/me akses-2');
    expect(t.sesi.accessToken, 'akses-2');
    expect(t.storage.isi[SesiStore.kunciRefresh], 'segar-2');
    expect(t.auth.pengguna, isNotNull);
  });

  test('beberapa 401 bersamaan hanya memicu satu refresh', () async {
    server.kedaluwarsakanAccess();

    final hasil = await Future.wait([profil(), profil(), profil()]);

    expect(hasil.map((r) => r.statusCode), everyElement(200));
    expect(server.jumlahRefresh, 1);
  });

  test('refresh ditolak menghapus sesi', () async {
    server
      ..kedaluwarsakanAccess()
      ..refreshSah.clear();

    final res = await profil();

    expect(res.statusCode, 401);
    expect(t.auth.pengguna, isNull);
    expect(t.storage.isi, isEmpty);
  });

  test('server tidak terjangkau saat refresh: sesi dipertahankan', () async {
    server
      ..kedaluwarsakanAccess()
      ..saatRefresh = () => throw http.ClientException('offline');

    final res = await profil();

    expect(res.statusCode, 401);
    expect(t.auth.pengguna, isNotNull);
    expect(t.storage.isi, isNotEmpty);
  });

  test('server galat 5xx saat refresh: sesi dipertahankan', () async {
    server
      ..kedaluwarsakanAccess()
      ..saatRefresh = () async => http.Response('galat', 502);

    await profil();

    expect(t.auth.pengguna, isNotNull);
  });

  test('akun dinonaktifkan saat sesi berjalan: keluar ke Login', () async {
    server.nonaktif.add('rina@roti.test');

    final res = await profil();

    expect(res.statusCode, 403);
    // Badan respons tetap bisa dibaca pemanggil.
    expect(ApiException.dariRespons(res).pesan, pesanAkunNonaktif);
    expect(t.auth.pengguna, isNull);
  });

  test('403 karena peran tidak menghapus sesi', () async {
    final res = await t.api.get(t.api.uri('/khusus-pemilik'));

    expect(res.statusCode, 403);
    expect(t.auth.pengguna, isNotNull);
  });

  test('401 dari /auth/login tidak memicu refresh', () async {
    await expectLater(
      t.auth.masuk('rina@roti.test', 'salah'),
      throwsA(isA<ApiException>()),
    );
    expect(server.jumlahRefresh, 0);
  });

  test('keluar saat refresh berjalan tidak menghidupkan sesi lagi', () async {
    final tahan = Completer<http.Response>();
    server
      ..kedaluwarsakanAccess()
      ..saatRefresh = () => tahan.future;

    final request = profil();
    await pumpEventQueue();
    await t.auth.keluar();
    tahan.complete(jsonRes({'access_token': 'x', 'refresh_token': 'y'}, 200));
    await request;

    expect(t.auth.pengguna, isNull);
    expect(t.sesi.accessToken, isNull);
  });
}
