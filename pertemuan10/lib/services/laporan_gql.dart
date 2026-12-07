import 'package:http/http.dart' as http;

import '../models/kegiatan.dart';
import '../models/laporan.dart';
import 'graphql_client.dart';
import 'laporan_api.dart';

/// Field yang dibaca [Ringkasan.fromJson] (`tabungan` dihitung ulang di Dart).
const fieldRingkasan =
    'tanggal jumlah_kegiatan selesai pemasukan pengeluaran '
    'pemasukan_selesai pengeluaran_selesai';

/// Field yang dibaca [LaporanHarian.fromJson].
const fieldLaporanHarian = '$fieldRingkasan per_kategori { kategori total }';

/// Versi GraphQL dari [LaporanApi], dengan method dan hasil yang sama.
class LaporanGql implements LaporanApi {
  LaporanGql({http.Client? client}) : _gql = GraphqlClient(client: client);

  final GraphqlClient _gql;

  /// [tanggal] berformat `yyyy-MM-dd`.
  @override
  Future<LaporanHarian> harian(String tanggal) async {
    final data = await _gql.jalankan(
      '''
      query LaporanHarian(\$tanggal: Date!) {
        laporan_harian(tanggal: \$tanggal) { $fieldLaporanHarian }
      }
      ''',
      {'tanggal': tanggal},
    );
    return LaporanHarian.fromJson(
      data['laporan_harian'] as Map<String, dynamic>,
    );
  }

  /// Map tanggal -> [Ringkasan] untuk setiap hari dalam rentang (urut naik).
  /// Rentang terbalik atau lebih dari 31 hari dilempar dengan `kode` 400.
  @override
  Future<Map<String, Ringkasan>> rentang(String mulai, String sampai) async {
    final data = await _gql.jalankan(
      '''
      query LaporanRentang(\$mulai: Date!, \$sampai: Date!) {
        laporan_rentang(mulai: \$mulai, sampai: \$sampai) { $fieldRingkasan }
      }
      ''',
      {'mulai': mulai, 'sampai': sampai},
    );
    return {
      for (final e
          in (data['laporan_rentang'] as List<dynamic>)
              .cast<Map<String, dynamic>>())
        e['tanggal'] as String: Ringkasan.fromJson(e),
    };
  }
}
