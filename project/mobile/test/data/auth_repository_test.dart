import 'package:flutter_test/flutter_test.dart';
import 'package:pos/data/models/pengguna.dart';
import 'package:pos/data/services/api_exception.dart';
import 'package:pos/data/services/sesi_store.dart';

import '../helpers.dart';

void main() {
  group('masuk', () {
    test('menyimpan token dan profil ke penyimpanan aman', () async {
      final t = Tumpukan();
      var diberiTahu = 0;
      t.auth.addListener(() => diberiTahu++);

      final p = await t.auth.masuk('  Rina@Roti.TEST ', 'Kasir12345');

      expect(p.peran, Peran.kasir);
      expect(t.auth.pengguna, p);
      expect(t.storage.isi.keys, {
        SesiStore.kunciAccess,
        SesiStore.kunciRefresh,
        SesiStore.kunciProfil,
      });
      expect(diberiTahu, 1);
      // Email dikirim dalam huruf kecil tanpa spasi.
      expect(t.server.log.first, 'POST /auth/login');
    });

    test('password salah: galat dari server, sesi tetap kosong', () async {
      final t = Tumpukan();

      await expectLater(
        t.auth.masuk('rina@roti.test', 'salah'),
        throwsA(
          isA<ApiException>()
              .having((e) => e.kode, 'kode', 401)
              .having((e) => e.pesan, 'pesan', 'Email atau password salah'),
        ),
      );
      expect(t.auth.pengguna, isNull);
      expect(t.storage.isi, isEmpty);
    });

    test('akun nonaktif ditolak dengan pesan dari server', () async {
      final t = Tumpukan()..server.nonaktif.add('rina@roti.test');

      await expectLater(
        t.auth.masuk('rina@roti.test', 'Kasir12345'),
        throwsA(
          isA<ApiException>().having(
            (e) => e.pesan,
            'pesan',
            pesanAkunNonaktif,
          ),
        ),
      );
    });
  });

  group('pulihkanSesi', () {
    test('memulihkan sesi tersimpan tanpa request ke server', () async {
      final server = ServerPalsu();
      final t = Tumpukan(
        server: server,
        storageAwal: Tumpukan.storageSesi(server, profilSari),
      );

      await t.auth.pulihkanSesi();

      expect(t.auth.pengguna?.nama, 'Sari Pratiwi');
      expect(t.auth.pengguna?.peran, Peran.pemilik);
      expect(server.log, isEmpty);
    });

    test('profil tersimpan rusak: sesi dihapus, bukan crash', () async {
      final t = Tumpukan(
        storageAwal: {
          SesiStore.kunciAccess: 'a',
          SesiStore.kunciRefresh: 'r',
          SesiStore.kunciProfil: '{bukan json',
        },
      );

      await t.auth.pulihkanSesi();

      expect(t.auth.pengguna, isNull);
      expect(t.storage.isi, isEmpty);
    });

    test('tanpa sesi tersimpan: belum login', () async {
      final t = Tumpukan();
      await t.auth.pulihkanSesi();
      expect(t.auth.pengguna, isNull);
    });
  });

  group('segarkanProfil', () {
    test('perubahan peran dari panel terbawa', () async {
      final server = ServerPalsu();
      final t = Tumpukan(
        server: server,
        storageAwal: Tumpukan.storageSesi(server, profilRina),
      );
      await t.auth.pulihkanSesi();
      server.akun['rina@roti.test'] = (
        password: 'Kasir12345',
        profil: {...profilRina, 'peran': 'pemilik'},
      );

      await t.auth.segarkanProfil();

      expect(t.auth.pengguna?.peran, Peran.pemilik);
    });

    test('offline: profil tersimpan tetap dipakai', () async {
      final server = ServerPalsu();
      final t = Tumpukan(
        server: server,
        storageAwal: Tumpukan.storageSesi(server, profilRina),
      );
      await t.auth.pulihkanSesi();
      server.saatProfil = () => throw Exception('offline');

      await t.auth.segarkanProfil();

      expect(t.auth.pengguna?.nama, 'Rina Wulandari');
    });
  });

  test('keluar menghapus sesi dan penyimpanan', () async {
    final t = Tumpukan();
    await t.auth.masuk('rina@roti.test', 'Kasir12345');

    await t.auth.keluar();

    expect(t.auth.pengguna, isNull);
    expect(t.storage.isi, isEmpty);
  });
}
