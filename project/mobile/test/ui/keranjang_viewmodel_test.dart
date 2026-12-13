import 'package:flutter_test/flutter_test.dart';
import 'package:pos/data/models/produk.dart';
import 'package:pos/data/models/transaksi.dart';
import 'package:pos/ui/kasir/viewmodel/keranjang_viewmodel.dart';

const croissant = Produk(
  id: 2,
  nama: 'Croissant',
  kategoriId: 2,
  harga: 15000,
  stok: 3,
);
const baguette = Produk(
  id: 1,
  nama: 'Baguette',
  kategoriId: 1,
  harga: 22000,
  stok: 18,
);
const banette = Produk(
  id: 4,
  nama: 'Banette',
  kategoriId: 1,
  harga: 20000,
  stok: 0,
);

void main() {
  late KeranjangViewModel k;
  var nomorKunci = 0;

  setUp(() {
    nomorKunci = 0;
    k = KeranjangViewModel(buatKunci: () => 'kunci-${++nomorKunci}');
  });

  test('ketukan menambah 1 dan total ikut berubah (US-07 KP 1, KP 4)', () {
    k.tambah(baguette);
    k.tambah(croissant);
    k.tambah(croissant);

    expect(k.jumlahUnit, 3);
    expect(k.total, 52000);
    expect(k.jumlahDi(croissant.id), 2);
    expect(k.isi, {1: 1, 2: 2});
    expect(k.item.map((i) => i.produk.nama), ['Baguette', 'Croissant']);
  });

  test('jumlah tidak dapat melebihi stok dan produk habis ditolak (KP 3)', () {
    expect(
      [for (var i = 0; i < 4; i++) k.tambah(croissant)],
      [true, true, true, false],
    );
    expect(k.jumlahDi(croissant.id), 3);
    expect(k.tambah(banette), isFalse);
    expect(k.aturJumlah(croissant.id, 4), 'Stok Croissant tinggal 3');
  });

  test('kurangi sampai 0 menghapus item; jumlah bisa diketik (KP 2)', () {
    k.tambah(croissant);
    k.tambah(croissant);
    k.kurangi(croissant.id);
    expect(k.jumlahDi(croissant.id), 1);
    k.kurangi(croissant.id);
    expect(k.kosong, isTrue);

    k.tambah(baguette);
    expect(k.aturJumlah(baguette.id, 5), isNull);
    expect(k.total, 110000);
    expect(k.aturJumlah(baguette.id, 0), isNull);
    expect(k.kosong, isTrue);
  });

  test('kunci idempoten tetap selama isi sama, baru setelah isi berubah', () {
    k.tambah(croissant);
    final pertama = k.kunciIdempoten;
    expect(
      k.kunciIdempoten,
      pertama,
      reason: 'percobaan ulang memakai kunci yang sama',
    );

    k.sinkronkan([croissant.copyWith(stok: 10)]);
    expect(
      k.kunciIdempoten,
      pertama,
      reason: 'stok/harga terbaru bukan perubahan isi',
    );

    k.tambah(croissant);
    expect(k.kunciIdempoten, isNot(pertama));

    final kedua = k.kunciIdempoten;
    k.kosongkan();
    k.tambah(croissant);
    expect(k.kunciIdempoten, isNot(kedua));
  });

  test('sinkronkan: harga baru terbawa, produk nonaktif ditandai (UAT-02)', () {
    k.tambah(croissant);
    k.tambah(baguette);

    k.sinkronkan([
      const Produk(
        id: 2,
        nama: 'Croissant',
        kategoriId: 2,
        harga: 16500,
        stok: 3,
      ),
    ]);

    expect(k.total, 16500 + 22000);
    final b = k.item.firstWhere((i) => i.produk.id == baguette.id);
    expect(b.dijual, isFalse);
    expect(k.adaMasalah, isTrue);
    expect(k.bisaBayar, isFalse);
    k.hapus(baguette.id);
    expect(k.bisaBayar, isTrue);
  });

  test('stok dari 409 ditandai tanpa mengubah jumlah', () {
    k.tambah(croissant);
    k.tambah(croissant);

    k.terapkanKekurangan([
      const ProdukKurang(produkId: 2, nama: 'Croissant', stok: 1, diminta: 2),
    ]);

    expect(k.jumlahDi(croissant.id), 2);
    expect(k.item.single.bermasalah, isTrue);
    expect(k.bisaBayar, isFalse);
    k.kurangi(croissant.id);
    expect(k.bisaBayar, isTrue);
  });
}
