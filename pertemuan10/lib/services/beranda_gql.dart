import 'package:http/http.dart' as http;

import '../models/kegiatan.dart';
import '../models/laporan.dart';
import 'graphql_client.dart';
import 'kegiatan_gql.dart';
import 'laporan_gql.dart';

/// Semua data yang dibutuhkan halaman Beranda untuk satu tanggal.
typedef DataBeranda = ({List<Kegiatan> kegiatan, LaporanHarian laporan});

/// Contoh keunggulan GraphQL: daftar kegiatan dan ringkasan hari itu diambil
/// dalam **satu** request. Lewat REST dibutuhkan dua request
/// (`GET /kegiatan?tanggal=` dan `GET /laporan/harian?tanggal=`).
class BerandaGql {
  BerandaGql({http.Client? client}) : _gql = GraphqlClient(client: client);

  final GraphqlClient _gql;

  /// [tanggal] berformat `yyyy-MM-dd`.
  Future<DataBeranda> muat(String tanggal) async {
    final data = await _gql.jalankan(
      '''
      query Beranda(\$tanggal: Date!) {
        kegiatan(tanggal: \$tanggal) { items { $fieldKegiatan } }
        laporan_harian(tanggal: \$tanggal) { $fieldLaporanHarian }
      }
      ''',
      {'tanggal': tanggal},
    );
    return (
      kegiatan: bacaDaftarKegiatan(data['kegiatan']),
      laporan: LaporanHarian.fromJson(
        data['laporan_harian'] as Map<String, dynamic>,
      ),
    );
  }
}
