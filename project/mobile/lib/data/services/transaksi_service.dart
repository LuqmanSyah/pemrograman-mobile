import 'dart:convert';

import '../../core/config/api_config.dart';
import '../../core/utils/format.dart';
import '../models/transaksi.dart';
import 'api_client.dart';
import 'api_exception.dart';

/// Pembungkus endpoint `/transaksi` (DESAIN-TEKNIS 5.2.3).
class TransaksiService {
  TransaksiService(this._client);

  final ApiClient _client;

  /// POST /transaksi tunai. [kunci] dikirim sebagai `Idempotency-Key`; kirim
  /// ulang dengan kunci yang sama tidak membuat transaksi ganda.
  ///
  /// Melempar [StokKurangException] untuk 409 dan [ApiException] untuk galat
  /// lain dari server.
  Future<Struk> buatTunai({
    required String kunci,
    required Map<int, int> item,
    required int uangDiterima,
  }) async {
    final res = await _client
        .post(
          _client.uri('/transaksi'),
          headers: {
            'Content-Type': 'application/json',
            'Idempotency-Key': kunci,
          },
          body: jsonEncode({
            'metode': MetodeBayar.tunai.json,
            'uang_diterima': uangDiterima,
            'item': [
              for (final MapEntry(:key, :value) in item.entries)
                {'produk_id': key, 'jumlah': value},
            ],
          }),
        )
        .timeout(batasWaktu);
    if (res.statusCode == 409) {
      final detail = ApiException.bacaDetail(res.body);
      if (detail case {'pesan': final String pesan, 'produk': final List p}) {
        throw StokKurangException(pesan, [
          for (final x in p) ProdukKurang.fromJson(x as Map<String, dynamic>),
        ]);
      }
    }
    cekRespons(res);
    return Struk.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }

  /// GET /transaksi untuk satu tanggal. [kasirId] hanya berlaku untuk pemilik.
  Future<List<TransaksiRingkas>> riwayat(
    DateTime tanggal, {
    int? kasirId,
  }) async {
    final res = cekRespons(
      await _client
          .get(
            _client.uri('/transaksi', {
              'tanggal': formatIsoTanggal(tanggal),
              'kasir_id': ?kasirId?.toString(),
            }),
          )
          .timeout(batasWaktu),
    );
    return [
      for (final t in jsonDecode(res.body) as List)
        TransaksiRingkas.fromJson(t as Map<String, dynamic>),
    ];
  }

  Future<Struk> detail(int id) async {
    final res = cekRespons(
      await _client.get(_client.uri('/transaksi/$id')).timeout(batasWaktu),
    );
    return Struk.fromJson(jsonDecode(res.body) as Map<String, dynamic>);
  }
}
