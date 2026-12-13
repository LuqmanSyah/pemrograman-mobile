import 'dart:math';

final _acak = Random.secure();

/// UUID versi 4 (RFC 9562) dari bilangan acak kriptografis, untuk header
/// `Idempotency-Key`. Ditulis sendiri agar tidak menambah paket.
String uuidV4() {
  final b = List<int>.generate(16, (_) => _acak.nextInt(256));
  b[6] = (b[6] & 0x0f) | 0x40; // versi 4
  b[8] = (b[8] & 0x3f) | 0x80; // varian RFC
  final hex = b.map((x) => x.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
      '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}
