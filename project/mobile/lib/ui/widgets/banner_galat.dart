import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Pesan galat di dalam layar (latar dangerSoft, teks danger), misalnya
/// "Email atau password salah" di layar Login.
class BannerGalat extends StatelessWidget {
  const BannerGalat(this.pesan, {super.key});

  final String pesan;

  @override
  Widget build(BuildContext context) => Semantics(
    liveRegion: true,
    child: Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.dangerSoft,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.error_outline, size: 20, color: AppColors.danger),
          const SizedBox(width: 8),
          Expanded(
            child: Text(
              pesan,
              style: Theme.of(context).textTheme.bodyMedium!
                  .copyWith(color: AppColors.danger),
            ),
          ),
        ],
      ),
    ),
  );
}
