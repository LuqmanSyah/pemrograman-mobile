import 'package:flutter_test/flutter_test.dart';
import 'package:pertemuan10/utils/format.dart';
import 'package:pertemuan10/utils/validasi.dart';

void main() {
  group('validasiPasswordBaru (latihan 3)', () {
    test('menerima password 8+ karakter berisi huruf dan angka', () {
      expect(validasiPasswordBaru('rahasia123'), isNull);
      expect(validasiPasswordBaru('A1bcdefg'), isNull);
    });

    test('menolak password kosong, pendek, atau terlalu panjang', () {
      expect(validasiPasswordBaru(''), 'Password wajib diisi');
      expect(validasiPasswordBaru(null), 'Password wajib diisi');
      expect(validasiPasswordBaru('abc123'), 'Password minimal 8 karakter');
      expect(
        validasiPasswordBaru('a1${'x' * 71}'),
        'Password maksimal 72 karakter',
      );
    });

    test('menolak password tanpa huruf atau tanpa angka', () {
      const pesan =
          'Password harus mengandung minimal satu huruf dan satu angka';
      expect(validasiPasswordBaru('hanyahuruf'), pesan);
      expect(validasiPasswordBaru('12345678'), pesan);
      expect(validasiPasswordBaru('--------'), pesan);
    });

    test('password login cukup tidak kosong', () {
      expect(validasiPasswordMasuk(''), 'Password wajib diisi');
      expect(validasiPasswordMasuk('lama'), isNull);
    });
  });

  group('validasiEmail dan validasiNama', () {
    test('email', () {
      expect(validasiEmail(''), 'Email wajib diisi');
      expect(validasiEmail('bukan-email'), 'Format email tidak valid');
      expect(validasiEmail('budi@contoh'), 'Format email tidak valid');
      expect(validasiEmail('budi @contoh.id'), 'Format email tidak valid');
      expect(validasiEmail('  budi@contoh.id  '), isNull);
    });

    test('nama', () {
      expect(validasiNama('   '), 'Nama wajib diisi');
      expect(validasiNama('x' * 101), 'Nama maksimal 100 karakter');
      expect(validasiNama('Budi'), isNull);
    });
  });

  test('inisialNama (latihan 4)', () {
    expect(inisialNama('Budi Santoso'), 'BS');
    expect(inisialNama('ani'), 'A');
    expect(inisialNama('  budi   setiawan  putra '), 'BP');
    expect(inisialNama('Ñandú'), 'Ñ');
    expect(inisialNama(''), '?');
    expect(inisialNama('   '), '?');
  });
}
