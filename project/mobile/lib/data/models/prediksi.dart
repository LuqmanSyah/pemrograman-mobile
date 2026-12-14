/// Model data prediksi, rekomendasi, dan risiko habis dari GraphQL
/// (PRD 5.7, 5.9, 5.10). Nama field mengikuti skema GraphQL (camelCase).
library;

/// Metode prediksi satu produk. Selain [model], produk diberi label
/// "pembanding" (US-20 KP 3).
enum MetodePrediksi {
  model('LightGBM'),
  seasonalNaive('seasonal naive'),
  rataRata7('rata-rata 7 hari');

  const MetodePrediksi(this.label);
  final String label;

  bool get pembanding => this != model;

  static MetodePrediksi dariJson(String s) => switch (s) {
    'model' => model,
    'seasonal_naive' => seasonalNaive,
    'rata_rata_7' => rataRata7,
    _ => throw FormatException('Metode prediksi tidak dikenal: $s'),
  };
}

DateTime _tanggal(Object? s) => DateTime.parse(s! as String);

/// Rekomendasi produksi satu produk untuk satu tanggal (US-21).
class Rekomendasi {
  const Rekomendasi({
    required this.produkId,
    required this.nama,
    required this.prediksiBulat,
    required this.pengaman,
    required this.stokLayakJual,
    required this.jumlah,
    required this.metode,
  });

  final int produkId;
  final String nama;

  /// round(ŷ), "Prediksi 58".
  final int prediksiBulat;

  /// kebutuhan − round(ŷ), "+ pengaman 4".
  final int pengaman;
  final int stokLayakJual;

  /// Jumlah yang disarankan dibuat (PRD 5.7).
  final int jumlah;
  final MetodePrediksi metode;

  static const field =
      'produk { id nama } prediksiBulat pengaman stokLayakJual jumlah metode';

  factory Rekomendasi.fromJson(Map<String, dynamic> j) => Rekomendasi(
    produkId: j['produk']['id'] as int,
    nama: j['produk']['nama'] as String,
    prediksiBulat: j['prediksiBulat'] as int,
    pengaman: j['pengaman'] as int,
    stokLayakJual: j['stokLayakJual'] as int,
    jumlah: j['jumlah'] as int,
    metode: MetodePrediksi.dariJson(j['metode'] as String),
  );
}

/// Produk yang diperkirakan habis sebelum toko tutup (US-22, PRD 5.9).
class RisikoHabis {
  const RisikoHabis({
    required this.produkId,
    required this.nama,
    required this.stok,
    required this.perkiraanTerjual,
    required this.selisih,
  });

  final int produkId;
  final String nama;
  final int stok;

  /// Perkiraan terjual sampai tutup (dibulatkan ke atas).
  final int perkiraanTerjual;

  /// stok − perkiraan, selalu negatif.
  final int selisih;

  static const field = 'produk { id nama } stok perkiraanTerjual selisih';

  factory RisikoHabis.fromJson(Map<String, dynamic> j) => RisikoHabis(
    produkId: j['produk']['id'] as int,
    nama: j['produk']['nama'] as String,
    stok: j['stok'] as int,
    perkiraanTerjual: j['perkiraanTerjual'] as int,
    selisih: j['selisih'] as int,
  );
}

/// Omzet satu hari untuk grafik 7 hari.
class TitikOmzet {
  const TitikOmzet(this.tanggal, this.omzet);

  final DateTime tanggal;
  final int omzet;

  factory TitikOmzet.fromJson(Map<String, dynamic> j) =>
      TitikOmzet(_tanggal(j['tanggal']), j['omzet'] as int);
}

/// Isi Dashboard pemilik (US-28), dari satu request GraphQL.
class Dashboard {
  const Dashboard({
    required this.tanggal,
    required this.omzet,
    required this.jumlahTransaksi,
    required this.jumlahNonTunai,
    required this.dataSampai,
    required this.omzetHarian,
    required this.berisikoHabis,
    required this.rekomendasiBesok,
  });

  final DateTime tanggal;
  final int omzet;
  final int jumlahTransaksi;
  final int jumlahNonTunai;

  /// Waktu transaksi lunas terakhir hari ini ("sampai 09.41").
  final DateTime? dataSampai;
  final List<TitikOmzet> omzetHarian;
  final List<RisikoHabis> berisikoHabis;
  final List<Rekomendasi> rekomendasiBesok;

  factory Dashboard.fromJson(Map<String, dynamic> j) => Dashboard(
    tanggal: _tanggal(j['tanggal']),
    omzet: j['omzet'] as int,
    jumlahTransaksi: j['jumlahTransaksi'] as int,
    jumlahNonTunai: j['jumlahNonTunai'] as int,
    dataSampai: j['dataSampai'] == null ? null : _tanggal(j['dataSampai']),
    omzetHarian: [
      for (final t in j['omzetHarian'] as List) TitikOmzet.fromJson(t),
    ],
    berisikoHabis: [
      for (final r in j['berisikoHabis'] as List) RisikoHabis.fromJson(r),
    ],
    rekomendasiBesok: [
      for (final r in j['rekomendasiBesok'] as List) Rekomendasi.fromJson(r),
    ],
  );
}

/// Rekomendasi satu tanggal beserta keterangan di atas daftar (P02).
class DaftarRekomendasi {
  const DaftarRekomendasi({
    required this.versiModel,
    required this.faktorPengaman,
    required this.rekomendasi,
  });

  /// "v3", atau null bila belum ada model aktif.
  final String? versiModel;
  final double faktorPengaman;
  final List<Rekomendasi> rekomendasi;
}

/// Prediksi satu hari. [nilai] null bila hari tutup atau belum diprediksi.
class TitikPrediksi {
  const TitikPrediksi({
    required this.tanggal,
    required this.nilai,
    required this.rekomendasi,
    required this.tutup,
  });

  final DateTime tanggal;
  final double? nilai;
  final int? rekomendasi;
  final bool tutup;

  factory TitikPrediksi.fromJson(Map<String, dynamic> j) => TitikPrediksi(
    tanggal: _tanggal(j['tanggal']),
    nilai: (j['nilai'] as num?)?.toDouble(),
    rekomendasi: j['rekomendasi'] as int?,
    tutup: j['tutup'] as bool,
  );
}

/// Prediksi 7 hari satu produk (tab "Prediksi 7 hari" di P02).
class PrediksiProduk {
  const PrediksiProduk({
    required this.produkId,
    required this.nama,
    required this.metode,
    required this.total,
    required this.hari,
  });

  final int produkId;
  final String nama;
  final MetodePrediksi metode;
  final double total;
  final List<TitikPrediksi> hari;

  factory PrediksiProduk.fromJson(Map<String, dynamic> j) => PrediksiProduk(
    produkId: j['produk']['id'] as int,
    nama: j['produk']['nama'] as String,
    metode: MetodePrediksi.dariJson(j['metode'] as String),
    total: (j['total'] as num).toDouble(),
    hari: [
      for (final h in j['hari'] as List)
        TitikPrediksi.fromJson({
          ...h as Map<String, dynamic>,
          'rekomendasi': null,
        }),
    ],
  );
}

/// Grafik detail produk (P03): aktual 4 minggu + prediksi 7 hari.
class GrafikPrediksi {
  const GrafikPrediksi({
    required this.nama,
    required this.metode,
    required this.wape,
    required this.aktual,
    required this.prediksi,
  });

  final String nama;

  /// null bila produk belum punya prediksi sama sekali.
  final MetodePrediksi? metode;

  /// WAPE produk ini pada periode uji model aktif, bila ada.
  final double? wape;

  /// Unit terjual per hari; null = toko tutup (tidak ada transaksi).
  final List<({DateTime tanggal, int? unit})> aktual;
  final List<TitikPrediksi> prediksi;

  factory GrafikPrediksi.fromJson(Map<String, dynamic> j) => GrafikPrediksi(
    nama: j['produk']['nama'] as String,
    metode: j['metode'] == null
        ? null
        : MetodePrediksi.dariJson(j['metode'] as String),
    wape: (j['wape'] as num?)?.toDouble(),
    aktual: [
      for (final a in j['aktual'] as List)
        (tanggal: _tanggal(a['tanggal']), unit: a['unit'] as int?),
    ],
    prediksi: [
      for (final p in j['prediksi'] as List) TitikPrediksi.fromJson(p),
    ],
  );
}
