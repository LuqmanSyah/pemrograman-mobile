/// Metode pembayaran (kolom `transaksi.metode`).
enum MetodeBayar {
  tunai('tunai', 'Tunai'),
  nonTunai('non_tunai', 'Non-tunai');

  const MetodeBayar(this.json, this.label);
  final String json;
  final String label;

  static MetodeBayar dariJson(String nilai) =>
      values.firstWhere((m) => m.json == nilai);
}

/// Status transaksi (DESAIN-TEKNIS 6.3).
enum StatusTransaksi {
  menungguPembayaran('menunggu_pembayaran', 'Menunggu'),
  lunas('lunas', 'Lunas'),
  gagal('gagal', 'Gagal'),
  dibatalkan('dibatalkan', 'Dibatalkan');

  const StatusTransaksi(this.json, this.label);
  final String json;
  final String label;

  static StatusTransaksi dariJson(String nilai) =>
      values.firstWhere((s) => s.json == nilai);
}

/// Kasir pembuat transaksi.
typedef KasirRingkas = ({int id, String nama});

KasirRingkas _kasir(Map<String, dynamic> j) =>
    (id: j['id'] as int, nama: j['nama'] as String);

/// Waktu dari server berupa ISO 8601 tanpa zona, artinya WIB
/// (DESAIN-TEKNIS 5.1). Dibaca sebagai waktu lokal apa adanya.
DateTime _waktu(String s) => DateTime.parse(s);

class ItemStruk {
  const ItemStruk({
    required this.produkId,
    required this.nama,
    required this.jumlah,
    required this.harga,
    required this.subtotal,
  });

  final int produkId;
  final String nama;
  final int jumlah;

  /// Harga saat transaksi terjadi.
  final int harga;
  final int subtotal;

  factory ItemStruk.fromJson(Map<String, dynamic> j) => ItemStruk(
    produkId: j['produk_id'] as int,
    nama: j['nama'] as String,
    jumlah: j['jumlah'] as int,
    harga: j['harga'] as int,
    subtotal: j['subtotal'] as int,
  );
}

/// Struk dari `POST /transaksi` dan `GET /transaksi/{id}` (US-09).
class Struk {
  const Struk({
    required this.id,
    required this.nomor,
    required this.waktu,
    required this.kasir,
    required this.metode,
    required this.status,
    required this.item,
    required this.total,
    this.uangDiterima,
    this.kembalian,
  });

  final int id;
  final String nomor;
  final DateTime waktu;
  final KasirRingkas kasir;
  final MetodeBayar metode;
  final StatusTransaksi status;
  final List<ItemStruk> item;
  final int total;
  final int? uangDiterima;
  final int? kembalian;

  int get jumlahUnit => item.fold(0, (n, i) => n + i.jumlah);

  factory Struk.fromJson(Map<String, dynamic> j) => Struk(
    id: j['id'] as int,
    nomor: j['nomor'] as String,
    waktu: _waktu(j['waktu'] as String),
    kasir: _kasir(j['kasir'] as Map<String, dynamic>),
    metode: MetodeBayar.dariJson(j['metode'] as String),
    status: StatusTransaksi.dariJson(j['status'] as String),
    item: [
      for (final i in j['item'] as List)
        ItemStruk.fromJson(i as Map<String, dynamic>),
    ],
    total: j['total'] as int,
    uangDiterima: j['uang_diterima'] as int?,
    kembalian: j['kembalian'] as int?,
  );
}

/// Satu baris riwayat dari `GET /transaksi` (US-10 KP 3).
class TransaksiRingkas {
  const TransaksiRingkas({
    required this.id,
    required this.nomor,
    required this.waktu,
    required this.kasir,
    required this.total,
    required this.metode,
    required this.status,
  });

  final int id;
  final String nomor;
  final DateTime waktu;
  final KasirRingkas kasir;
  final int total;
  final MetodeBayar metode;
  final StatusTransaksi status;

  factory TransaksiRingkas.fromJson(Map<String, dynamic> j) => TransaksiRingkas(
    id: j['id'] as int,
    nomor: j['nomor'] as String,
    waktu: _waktu(j['waktu'] as String),
    kasir: _kasir(j['kasir'] as Map<String, dynamic>),
    total: j['total'] as int,
    metode: MetodeBayar.dariJson(j['metode'] as String),
    status: StatusTransaksi.dariJson(j['status'] as String),
  );
}

/// Produk yang stoknya kurang pada balasan 409 `POST /transaksi`.
class ProdukKurang {
  const ProdukKurang({
    required this.produkId,
    required this.nama,
    required this.stok,
    required this.diminta,
  });

  final int produkId;
  final String nama;

  /// Jumlah yang masih bisa dijual (0: habis atau tidak dijual lagi).
  final int stok;
  final int diminta;

  factory ProdukKurang.fromJson(Map<String, dynamic> j) => ProdukKurang(
    produkId: j['produk_id'] as int,
    nama: j['nama'] as String,
    stok: j['stok'] as int,
    diminta: j['diminta'] as int,
  );
}
