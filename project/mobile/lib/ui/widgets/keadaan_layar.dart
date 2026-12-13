import 'package:flutter/material.dart';

import '../../core/theme/app_colors.dart';

/// Keadaan layar sebelum data ada (DESAIN-TEKNIS 8.4): memuat, atau galat
/// dengan tombol Coba lagi. Dapat ditarik untuk memuat ulang.
class KeadaanLayar extends StatelessWidget {
  const KeadaanLayar({super.key, this.galat, required this.onCobaLagi});

  final String? galat;
  final VoidCallback onCobaLagi;

  @override
  Widget build(BuildContext context) {
    if (galat == null) {
      return const Center(child: CircularProgressIndicator());
    }
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(
              Icons.cloud_off_outlined,
              size: 40,
              color: AppColors.muted,
            ),
            const SizedBox(height: 12),
            Text(
              galat!,
              textAlign: TextAlign.center,
              style: Theme.of(context).textTheme.bodyMedium!
                  .copyWith(color: AppColors.muted),
            ),
            const SizedBox(height: 16),
            OutlinedButton(
              onPressed: onCobaLagi,
              child: const Text('Coba lagi'),
            ),
          ],
        ),
      ),
    );
  }
}

/// Teks kosong di tengah daftar yang tetap bisa ditarik (pull-to-refresh).
class DaftarKosong extends StatelessWidget {
  const DaftarKosong(this.pesan, {super.key});

  final String pesan;

  @override
  Widget build(BuildContext context) => ListView(
    physics: const AlwaysScrollableScrollPhysics(),
    children: [
      Padding(
        padding: const EdgeInsets.fromLTRB(24, 64, 24, 24),
        child: Text(
          pesan,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyMedium!
              .copyWith(color: AppColors.muted),
        ),
      ),
    ],
  );
}

/// Snackbar galat dengan aksi Coba lagi (panduan gaya), dipakai bila data
/// lama masih tampil tetapi pemuatan ulang gagal.
void tampilkanGalatMuat(
  BuildContext context,
  String pesan,
  VoidCallback cobaLagi,
) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(
      SnackBar(
        content: Text(pesan),
        action: SnackBarAction(label: 'Coba lagi', onPressed: cobaLagi),
      ),
    );
}
