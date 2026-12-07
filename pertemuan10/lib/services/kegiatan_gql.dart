import 'package:http/http.dart' as http;

import '../models/kegiatan.dart';
import 'graphql_client.dart';
import 'kegiatan_api.dart';

/// Field kegiatan yang diminta dari server: sama dengan yang dibaca
/// [Kegiatan.fromJson], jadi `created_at`/`updated_at` tidak ikut diunduh.
const fieldKegiatan = 'id judul tanggal selesai tipe nominal kategori';

/// Versi GraphQL dari [KegiatanApi], dengan method dan hasil yang sama.
///
/// `implements KegiatanApi`: halaman yang menerima `KegiatanApi` dapat diberi
/// objek ini tanpa perubahan apa pun. Galat dilempar sebagai
/// [GraphqlException] (turunan `ApiException`, dengan `kode` setara REST).
class KegiatanGql implements KegiatanApi {
  /// [client] sama seperti di [KegiatanApi]: bawaannya `ApiClient`.
  KegiatanGql({http.Client? client}) : _gql = GraphqlClient(client: client);

  final GraphqlClient _gql;

  /// Sama dengan GET /kegiatan: maksimal 50 kegiatan, opsional per [tanggal].
  @override
  Future<List<Kegiatan>> daftar({String? tanggal}) async {
    final data = await _gql.jalankan(
      '''
      query DaftarKegiatan(\$tanggal: Date) {
        kegiatan(tanggal: \$tanggal) { items { $fieldKegiatan } }
      }
      ''',
      {'tanggal': tanggal},
    );
    return bacaDaftarKegiatan(data['kegiatan']);
  }

  @override
  Future<Kegiatan> tambah(Kegiatan k) async {
    final data = await _gql.jalankan(
      '''
      mutation TambahKegiatan(\$data: KegiatanInput!) {
        tambah_kegiatan(data: \$data) { $fieldKegiatan }
      }
      ''',
      {'data': k.toJson()},
    );
    return Kegiatan.fromJson(data['tambah_kegiatan'] as Map<String, dynamic>);
  }

  /// Mengganti seluruh data (seperti PUT). [k] wajib memiliki `id`.
  @override
  Future<Kegiatan> ubah(Kegiatan k) async {
    final id = k.id;
    if (id == null) {
      throw ArgumentError.value(k, 'k', 'Kegiatan belum memiliki id');
    }
    final data = await _gql.jalankan(
      '''
      mutation GantiKegiatan(\$id: Int!, \$data: KegiatanInput!) {
        ganti_kegiatan(id: \$id, data: \$data) { $fieldKegiatan }
      }
      ''',
      {'id': id, 'data': k.toJson()},
    );
    return Kegiatan.fromJson(data['ganti_kegiatan'] as Map<String, dynamic>);
  }

  /// Hanya mengubah `selesai` (seperti PATCH).
  @override
  Future<Kegiatan> setSelesai(int id, bool selesai) async {
    final data = await _gql.jalankan(
      '''
      mutation SetSelesai(\$id: Int!, \$selesai: Boolean!) {
        ubah_kegiatan(id: \$id, data: {selesai: \$selesai}) { $fieldKegiatan }
      }
      ''',
      {'id': id, 'selesai': selesai},
    );
    return Kegiatan.fromJson(data['ubah_kegiatan'] as Map<String, dynamic>);
  }

  @override
  Future<void> hapus(int id) async {
    await _gql.jalankan(
      r'mutation HapusKegiatan($id: Int!) { hapus_kegiatan(id: $id) }',
      {'id': id},
    );
  }
}

/// Membaca `HalamanKegiatan { items { ... } }` menjadi daftar [Kegiatan].
List<Kegiatan> bacaDaftarKegiatan(Object? halaman) {
  final items = (halaman as Map<String, dynamic>)['items'] as List<dynamic>;
  return items
      .map((e) => Kegiatan.fromJson(e as Map<String, dynamic>))
      .toList();
}
