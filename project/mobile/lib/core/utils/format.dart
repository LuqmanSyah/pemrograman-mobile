/// Format tampilan Rupiah dan waktu WIB (NFR-09). Hanya dipakai di lapisan
/// tampilan; nilai uang tetap bilangan bulat rupiah.
library;

const _bulan = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'Mei',
  'Jun',
  'Jul',
  'Agu',
  'Sep',
  'Okt',
  'Nov',
  'Des',
];

/// 52000 -> "52.000".
String formatAngka(int nilai) {
  final teks = nilai.abs().toString();
  final buf = StringBuffer(nilai < 0 ? '-' : '');
  for (var i = 0; i < teks.length; i++) {
    if (i > 0 && (teks.length - i) % 3 == 0) buf.write('.');
    buf.write(teks[i]);
  }
  return buf.toString();
}

/// 52000 -> "Rp52.000"; -2000 -> "-Rp2.000".
String formatRupiah(int nilai) =>
    nilai < 0 ? '-Rp${formatAngka(-nilai)}' : 'Rp${formatAngka(nilai)}';

/// "Rp52.000" atau "52.000" -> 52000. Selain angka diabaikan.
int bacaAngka(String teks) {
  final angka = teks.replaceAll(RegExp(r'[^0-9]'), '');
  return angka.isEmpty ? 0 : int.parse(angka);
}

String _dua(int n) => n.toString().padLeft(2, '0');

/// "09.41" (pemisah titik sesuai kebiasaan Indonesia).
String formatJam(DateTime w) => '${_dua(w.hour)}.${_dua(w.minute)}';

/// "13 Des 2026".
String formatTanggal(DateTime w) => '${w.day} ${_bulan[w.month - 1]} ${w.year}';

/// "13 Des 2026, 09.41 WIB" (struk).
String formatWaktu(DateTime w) => '${formatTanggal(w)}, ${formatJam(w)} WIB';

/// "Hari ini, 13 Des 2026" bila [tanggal] sama dengan [hariIni].
String formatTanggalRelatif(DateTime tanggal, DateTime hariIni) {
  final sama =
      tanggal.year == hariIni.year &&
      tanggal.month == hariIni.month &&
      tanggal.day == hariIni.day;
  return sama ? 'Hari ini, ${formatTanggal(tanggal)}' : formatTanggal(tanggal);
}

/// "2026-12-13" untuk parameter query API.
String formatIsoTanggal(DateTime w) =>
    '${w.year}-${_dua(w.month)}-${_dua(w.day)}';
