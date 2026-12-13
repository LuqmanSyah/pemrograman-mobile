import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Isian "Cari produk" (wireframe M02, M09).
class KolomCari extends StatefulWidget {
  const KolomCari({super.key, required this.onChanged});

  final ValueChanged<String> onChanged;

  @override
  State<KolomCari> createState() => _KolomCariState();
}

class _KolomCariState extends State<KolomCari> {
  final _ctrl = TextEditingController();

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => TextField(
    controller: _ctrl,
    onChanged: (v) {
      setState(() {});
      widget.onChanged(v);
    },
    textInputAction: TextInputAction.search,
    decoration: InputDecoration(
      hintText: 'Cari produk',
      suffixIcon: _ctrl.text.isEmpty
          ? const Icon(Icons.search, color: AppColors.muted)
          : IconButton(
              tooltip: 'Hapus pencarian',
              icon: const Icon(Icons.close, color: AppColors.muted),
              onPressed: () {
                _ctrl.clear();
                setState(() {});
                widget.onChanged('');
              },
            ),
    ),
  );
}
