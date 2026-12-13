/// Peran akun aplikasi. Menentukan layar awal dan menu navigasi (US-01 KP 1).
enum Peran {
  kasir('Kasir'),
  pemilik('Pemilik');

  const Peran(this.label);
  final String label;

  static Peran dariJson(String nilai) => switch (nilai) {
    'kasir' => Peran.kasir,
    'pemilik' => Peran.pemilik,
    // Akun "sistem" tidak bisa login, jadi tidak pernah sampai di aplikasi.
    _ => throw FormatException('Peran tidak dikenal: $nilai'),
  };
}

/// Profil dari `GET /users/me` (skema `UserOut` di backend).
class Pengguna {
  const Pengguna({
    required this.id,
    required this.nama,
    required this.email,
    required this.peran,
  });

  final int id;
  final String nama;
  final String email;
  final Peran peran;

  /// Inisial untuk avatar, misalnya "Rina Wulandari" -> "RW".
  String get inisial {
    final kata = nama.trim().split(RegExp(r'\s+')).where((k) => k.isNotEmpty);
    return kata.take(2).map((k) => k[0].toUpperCase()).join();
  }

  factory Pengguna.fromJson(Map<String, dynamic> j) => Pengguna(
    id: j['id'] as int,
    nama: j['nama'] as String,
    email: j['email'] as String,
    peran: Peran.dariJson(j['peran'] as String),
  );

  /// Nama field sama dengan respons server, sehingga hasilnya dapat dibaca lagi
  /// dengan [Pengguna.fromJson] (dipakai saat menyimpan profil di storage).
  Map<String, Object?> toJson() => {
    'id': id,
    'nama': nama,
    'email': email,
    'peran': peran.name,
  };

  @override
  bool operator ==(Object other) =>
      other is Pengguna &&
      other.id == id &&
      other.nama == nama &&
      other.email == email &&
      other.peran == peran;

  @override
  int get hashCode => Object.hash(id, nama, email, peran);
}
