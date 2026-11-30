// Validator form Login dan Daftar. Aturannya sama dengan skema Pydantic di
// backend (UserCreate), sehingga kesalahan umum sudah tertangkap sebelum
// request dikirim.

const passwordMin = 8;
const passwordMaks = 72;

final _huruf = RegExp('[A-Za-z]');
final _angka = RegExp('[0-9]');
// Sengaja longgar: validasi lengkap tetap dilakukan server (email-validator).
final _formatEmail = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

String? validasiNama(String? nilai) {
  final teks = nilai?.trim() ?? '';
  if (teks.isEmpty) return 'Nama wajib diisi';
  if (teks.length > 100) return 'Nama maksimal 100 karakter';
  return null;
}

String? validasiEmail(String? nilai) {
  final teks = nilai?.trim() ?? '';
  if (teks.isEmpty) return 'Email wajib diisi';
  if (!_formatEmail.hasMatch(teks)) return 'Format email tidak valid';
  return null;
}

/// Password saat login: cukup tidak kosong. Aturan kekuatan tidak dicek agar
/// akun lama tetap bisa masuk walaupun aturannya berubah.
String? validasiPasswordMasuk(String? nilai) =>
    (nilai == null || nilai.isEmpty) ? 'Password wajib diisi' : null;

/// Password akun baru (latihan 3): 8–72 karakter, minimal satu huruf dan
/// satu angka.
String? validasiPasswordBaru(String? nilai) {
  final teks = nilai ?? '';
  if (teks.isEmpty) return 'Password wajib diisi';
  if (teks.length < passwordMin) {
    return 'Password minimal $passwordMin karakter';
  }
  if (teks.length > passwordMaks) {
    return 'Password maksimal $passwordMaks karakter';
  }
  if (!_huruf.hasMatch(teks) || !_angka.hasMatch(teks)) {
    return 'Password harus mengandung minimal satu huruf dan satu angka';
  }
  return null;
}
