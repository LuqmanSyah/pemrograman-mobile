import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Pengisi sementara untuk tab yang dikerjakan di tahap berikutnya.
class HalamanSegera extends StatelessWidget {
  const HalamanSegera({super.key, required this.judul, required this.tahap});

  final String judul;

  /// Tahap pengerjaan di PRD bagian 13, misalnya "M4".
  final String tahap;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(judul)),
    body: Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          '$judul dikerjakan pada tahap $tahap.',
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyMedium!
              .copyWith(color: AppColors.muted),
        ),
      ),
    ),
  );
}
