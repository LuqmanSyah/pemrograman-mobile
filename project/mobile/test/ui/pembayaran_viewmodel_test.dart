import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:pos/data/models/produk.dart';
import 'package:pos/ui/kasir/viewmodel/keranjang_viewmodel.dart';
import 'package:pos/ui/pembayaran/viewmodel/pembayaran_viewmodel.dart';

import '../helpers.dart';

void main() {
  late Tumpukan t;
  late KeranjangViewModel keranjang;
  late PembayaranViewModel vm;

  Future<List<Produk>> katalog() async => (await t.produk.katalog()).produk;

  setUp(() async {
    t = Tumpukan();
    await t.masuk();
    keranjang = KeranjangViewModel();
    final p = await katalog();
    keranjang
      ..tambah(p[0]) // Baguette 22.000
      ..tambah(p[1]) // Croissant 15.000
      ..tambah(p[1]);
    vm = PembayaranViewModel(t.transaksi, keranjang);
  });

  test(
    'Selesaikan aktif hanya bila uang cukup; kembalian dihitung (KP 1-3)',
    () {
      expect(vm.total, 52000);
      expect(vm.tombolCepat, [52000, 20000, 50000, 100000]);
      expect(vm.bisaSelesaikan, isFalse);

      vm.aturUang(50000);
      expect(vm.uangCukup, isFalse);
      expect(vm.kembalian, -2000);
      expect(vm.bisaSelesaikan, isFalse);

      vm.aturUang(100000);
      expect(vm.kembalian, 48000);
      expect(vm.bisaSelesaikan, isTrue);

      vm.aturUang(vm.tombolCepat.first);
      expect(vm.kembalian, 0);
      expect(vm.bisaSelesaikan, isTrue);
    },
  );

  test(
    'berhasil: struk kembali, keranjang kosong, stok server berkurang',
    () async {
      vm.aturUang(100000);

      final struk = await vm.selesaikan();

      expect(struk!.total, 52000);
      expect(struk.kembalian, 48000);
      expect(keranjang.kosong, isTrue);
      expect(t.server.transaksi, hasLength(1));
      expect(t.server.produk[1]['stok'], 22);
      expect(vm.galat, isNull);
    },
  );

  test('Selesaikan tidak terkirim dua kali (KP 5)', () async {
    vm.aturUang(100000);
    final status = <bool>[];
    vm.addListener(() => status.add(vm.sedangMengirim));

    final a = vm.selesaikan();
    expect(vm.bisaSelesaikan, isFalse);
    final b = await vm.selesaikan();
    await a;

    expect(b, isNull);
    expect(t.server.kunciDiterima, hasLength(1));
    expect(status.first, isTrue);
    expect(status.last, isFalse);
  });

  test(
    'stok kurang (409): pesan, daftar produk, keranjang utuh (KP 4)',
    () async {
      // Kasir lain baru saja menjual Croissant sampai tersisa 1.
      t.server.produk[1]['stok'] = 1;
      vm.aturUang(100000);

      final struk = await vm.selesaikan();

      expect(struk, isNull);
      expect(vm.galat, 'Stok tidak cukup: Croissant (tersisa 1)');
      expect(vm.kekurangan.single.nama, 'Croissant');
      expect(keranjang.jumlahUnit, 3, reason: 'keranjang tidak dikosongkan');
      expect(keranjang.item.last.bermasalah, isTrue);
      expect(vm.bisaSelesaikan, isFalse);

      keranjang.kurangi(2);
      expect(vm.bisaSelesaikan, isTrue);
      expect((await vm.selesaikan())!.total, 37000);
    },
  );

  test(
    'UAT-05: respons hilang lalu dikirim ulang, hanya satu transaksi',
    () async {
      // Server menyimpan transaksi, tetapi balasannya tidak sampai.
      t.server.setelahTransaksiTersimpan = () {
        t.server.setelahTransaksiTersimpan = null;
        throw http.ClientException('Connection reset by peer');
      };
      vm.aturUang(100000);

      expect(await vm.selesaikan(), isNull);
      expect(vm.hasilTidakPasti, isTrue);
      expect(vm.galat, pesanHasilTidakPasti);
      expect(keranjang.jumlahUnit, 3, reason: 'keranjang tetap utuh (KP 6)');

      final struk = await vm.selesaikan();

      expect(struk, isNotNull);
      expect(vm.hasilTidakPasti, isFalse);
      expect(t.server.transaksi, hasLength(1));
      expect(
        t.server.kunciDiterima.toSet(),
        hasLength(1),
        reason: 'kunci yang sama',
      );
      expect(
        t.server.produk[1]['stok'],
        22,
        reason: 'stok hanya berkurang sekali',
      );
      expect(keranjang.kosong, isTrue);
    },
  );

  test('galat server biasa ditampilkan dan keranjang tetap', () async {
    final vmLain = PembayaranViewModel(
      Tumpukan(klien: _Rusak()).transaksi,
      keranjang,
    );
    vmLain.aturUang(100000);
    expect(await vmLain.selesaikan(), isNull);
    expect(vmLain.galat, 'Server membalas kode 502');
    expect(vmLain.hasilTidakPasti, isFalse);
    expect(keranjang.kosong, isFalse);
  });
}

class _Rusak extends http.BaseClient {
  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) async =>
      http.StreamedResponse(Stream.value('Bad Gateway'.codeUnits), 502);
}
