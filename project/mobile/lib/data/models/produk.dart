/// Kategori aktif dari `GET /kategori` (filter katalog).
class Kategori {
  const Kategori({required this.id, required this.nama, required this.urutan});

  final int id;
  final String nama;
  final int urutan;

  factory Kategori.fromJson(Map<String, dynamic> j) => Kategori(
    id: j['id'] as int,
    nama: j['nama'] as String,
    urutan: j['urutan'] as int,
  );
}

/// Produk katalog dari `GET /produk` (US-06).
class Produk {
  const Produk({
    required this.id,
    required this.nama,
    required this.kategoriId,
    required this.harga,
    required this.stok,
    this.fotoUrl,
  });

  final int id;
  final String nama;
  final int kategoriId;

  /// Harga saat ini dalam rupiah.
  final int harga;
  final int stok;

  /// URL lengkap foto, atau null: tampilkan gambar pengganti.
  final String? fotoUrl;

  /// Ditandai "Habis" dan tidak dapat dipilih (US-06 KP 3).
  bool get habis => stok <= 0;

  Produk copyWith({int? stok}) => Produk(
    id: id,
    nama: nama,
    kategoriId: kategoriId,
    harga: harga,
    stok: stok ?? this.stok,
    fotoUrl: fotoUrl,
  );

  factory Produk.fromJson(Map<String, dynamic> j) => Produk(
    id: j['id'] as int,
    nama: j['nama'] as String,
    kategoriId: j['kategori_id'] as int,
    harga: j['harga'] as int,
    stok: j['stok'] as int,
    fotoUrl: j['foto_url'] as String?,
  );
}

/// Satu baris layar Stok dari `GET /stok` (US-19).
class StokProduk {
  const StokProduk({
    required this.id,
    required this.nama,
    required this.kategori,
    required this.stok,
  });

  final int id;
  final String nama;
  final String kategori;
  final int stok;

  factory StokProduk.fromJson(Map<String, dynamic> j) => StokProduk(
    id: j['id'] as int,
    nama: j['nama'] as String,
    kategori: j['kategori'] as String,
    stok: j['stok'] as int,
  );
}
