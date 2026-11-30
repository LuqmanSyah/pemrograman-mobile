import '../utils/format.dart';

/// Profil pengguna dari `GET /users/me` (skema `UserOut` di backend).
class Pengguna {
  const Pengguna({
    required this.id,
    required this.nama,
    required this.email,
    this.targetHarian = 20000,
  });

  final int id;
  final String nama;
  final String email;
  final int targetHarian;

  /// Inisial untuk avatar, misalnya "Budi Santoso" -> "BS" (latihan 4).
  String get inisial => inisialNama(nama);

  factory Pengguna.fromJson(Map<String, dynamic> j) => Pengguna(
    id: j['id'] as int,
    nama: j['nama'] as String,
    email: j['email'] as String,
    targetHarian: j['target_harian'] as int,
  );

  /// Nama field sama dengan respons server, jadi hasil [toJson] dapat dibaca
  /// lagi dengan [Pengguna.fromJson] (dipakai saat menyimpan profil di storage).
  Map<String, Object?> toJson() => {
    'id': id,
    'nama': nama,
    'email': email,
    'target_harian': targetHarian,
  };
}
