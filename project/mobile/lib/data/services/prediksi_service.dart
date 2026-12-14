import '../../core/utils/format.dart';
import '../models/prediksi.dart';
import 'graphql_client.dart';

/// Query GraphQL untuk Dashboard, Prediksi, dan tanda risiko di Stok
/// (PRD 8.2). Semua query khusus pemilik.
class PrediksiService {
  PrediksiService(this._gql);

  final GraphqlClient _gql;

  /// Dashboard P01 dalam **satu** request (US-28 KP 2).
  Future<Dashboard> dashboard() async {
    final data = await _gql.jalankan('''
      query Dashboard {
        dashboard {
          tanggal omzet jumlahTransaksi jumlahNonTunai dataSampai
          omzetHarian(hari: 7) { tanggal omzet }
          berisikoHabis { ${RisikoHabis.field} }
          rekomendasiBesok(batas: 4) { ${Rekomendasi.field} }
        }
      }
    ''');
    return Dashboard.fromJson(data['dashboard'] as Map<String, dynamic>);
  }

  Future<DaftarRekomendasi> rekomendasi(DateTime tanggal) async {
    final data = await _gql.jalankan(
      '''
      query Rekomendasi(\$tanggal: Date!) {
        modelAktif { versi }
        pengaturan { faktorPengaman }
        rekomendasiProduksi(tanggal: \$tanggal) { ${Rekomendasi.field} }
      }
      ''',
      {'tanggal': formatIsoTanggal(tanggal)},
    );
    return DaftarRekomendasi(
      versiModel:
          (data['modelAktif'] as Map<String, dynamic>?)?['versi'] as String?,
      faktorPengaman: (data['pengaturan']['faktorPengaman'] as num).toDouble(),
      rekomendasi: [
        for (final r in data['rekomendasiProduksi'] as List)
          Rekomendasi.fromJson(r),
      ],
    );
  }

  Future<List<PrediksiProduk>> daftarPrediksi() async {
    final data = await _gql.jalankan('''
      query DaftarPrediksi {
        daftarPrediksi {
          produk { id nama } metode total hari { tanggal nilai tutup }
        }
      }
    ''');
    return [
      for (final p in data['daftarPrediksi'] as List)
        PrediksiProduk.fromJson(p),
    ];
  }

  Future<GrafikPrediksi> grafik(int produkId) async {
    final data = await _gql.jalankan(
      '''
      query Grafik(\$id: Int!) {
        prediksi(produkId: \$id) {
          produk { nama } metode wape
          aktual { tanggal unit }
          prediksi { tanggal nilai rekomendasi tutup }
        }
      }
      ''',
      {'id': produkId},
    );
    return GrafikPrediksi.fromJson(data['prediksi'] as Map<String, dynamic>);
  }

  Future<List<RisikoHabis>> berisikoHabis() async {
    final data = await _gql.jalankan(
      'query Risiko { produkBerisikoHabis { ${RisikoHabis.field} } }',
    );
    return [
      for (final r in data['produkBerisikoHabis'] as List)
        RisikoHabis.fromJson(r),
    ];
  }
}
