// Validator form. Sengaja longgar: validasi lengkap tetap dilakukan server.

final _formatEmail = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

String? validasiEmail(String? nilai) {
  final teks = nilai?.trim() ?? '';
  if (teks.isEmpty) return 'Email wajib diisi';
  if (!_formatEmail.hasMatch(teks)) return 'Format email tidak valid';
  return null;
}

/// Password saat login cukup tidak kosong; aturan kekuatan diperiksa panel
/// saat admin membuat akun.
String? validasiPasswordMasuk(String? nilai) =>
    (nilai == null || nilai.isEmpty) ? 'Password wajib diisi' : null;
