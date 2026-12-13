import 'package:flutter/material.dart';

/// Warna dari Panduan Gaya Mobile (docs/wireframe/mobile/panduan-gaya.png).
abstract final class AppColors {
  static const primary = Color(0xFFC2410C);
  static const primarySoft = Color(0xFFFFF1E8);
  static const onPrimarySoft = Color(0xFF9A3412);
  static const dark = Color(0xFF2A211B);
  static const background = Color(0xFFFAF7F4);
  static const surface = Color(0xFFFFFFFF);
  static const text = Color(0xFF221B16);
  static const muted = Color(0xFF776A60);
  static const border = Color(0xFFE8DFD7);
  static const disabled = Color(0xFFA8A29E);

  // Warna status selalu dipasangkan dengan teks, tidak berdiri sendiri.
  static const success = Color(0xFF15803D);
  static const successSoft = Color(0xFFDCFCE7);
  static const warning = Color(0xFFB45309);
  static const warningSoft = Color(0xFFFEF3C7);
  static const danger = Color(0xFFB91C1C);
  static const dangerSoft = Color(0xFFFEE2E2);
  static const neutral = Color(0xFF57534E);
  static const neutralSoft = Color(0xFFF1EDE9);
}
