import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';
import '../../data/models/transaksi.dart';

/// Chip status: latar lembut + teks (panduan gaya). Warna selalu disertai teks.
class ChipStatus extends StatelessWidget {
  const ChipStatus(
    this.label, {
    super.key,
    required this.latar,
    required this.teks,
  });

  /// "Habis" pada katalog dan daftar stok.
  const ChipStatus.habis({super.key})
    : label = 'Habis',
      latar = AppColors.dangerSoft,
      teks = AppColors.danger;

  factory ChipStatus.transaksi(StatusTransaksi s, {Key? key}) {
    final (latar, teks) = switch (s) {
      StatusTransaksi.lunas => (AppColors.successSoft, AppColors.success),
      StatusTransaksi.menungguPembayaran => (
        AppColors.warningSoft,
        AppColors.warning,
      ),
      StatusTransaksi.gagal => (AppColors.dangerSoft, AppColors.danger),
      StatusTransaksi.dibatalkan => (AppColors.neutralSoft, AppColors.neutral),
    };
    return ChipStatus(s.label, key: key, latar: latar, teks: teks);
  }

  final String label;
  final Color latar;
  final Color teks;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
    decoration: BoxDecoration(
      color: latar,
      borderRadius: BorderRadius.circular(999),
    ),
    child: Text(
      label,
      style: Theme.of(context).textTheme.labelSmall!.copyWith(color: teks),
    ),
  );
}
