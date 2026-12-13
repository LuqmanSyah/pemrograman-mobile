import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Label di atas isian, sesuai Panduan Gaya (bukan label melayang Material).
class IsianBerlabel extends StatelessWidget {
  const IsianBerlabel({super.key, required this.label, required this.child});

  final String label;
  final Widget child;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Text(
        label,
        style: Theme.of(context).textTheme.bodySmall!
            .copyWith(color: AppColors.muted),
      ),
      const SizedBox(height: 8),
      child,
    ],
  );
}
