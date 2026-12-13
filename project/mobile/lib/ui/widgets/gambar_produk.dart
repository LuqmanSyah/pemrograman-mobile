import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Foto produk dari `foto_url`, atau gambar pengganti bila produk tidak
/// berfoto atau foto gagal dimuat (US-05 KP 5).
class GambarProduk extends StatelessWidget {
  const GambarProduk({super.key, required this.url, this.redup = false});

  final String? url;

  /// Produk habis: gambar dipudarkan.
  final bool redup;

  @override
  Widget build(BuildContext context) {
    final pengganti = Container(
      color: AppColors.primarySoft,
      alignment: Alignment.center,
      child: const Icon(
        Icons.bakery_dining_outlined,
        size: 36,
        color: Color(0xFFE0A47A),
        semanticLabel: 'Tanpa foto',
      ),
    );
    final gambar = url == null
        ? pengganti
        : Image.network(
            url!,
            fit: BoxFit.cover,
            errorBuilder: (_, _, _) => pengganti,
            frameBuilder: (_, anak, frame, sinkron) =>
                sinkron || frame != null ? anak : pengganti,
          );
    return Opacity(opacity: redup ? 0.45 : 1, child: gambar);
  }
}
