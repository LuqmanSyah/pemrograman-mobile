import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/config/api_config.dart';
import '../../../core/theme/app_colors.dart';
import '../../../data/repositories/auth_repository.dart';
import '../viewmodel/profil_viewmodel.dart';

/// Layar Profil (wireframe M10): info akun dan tombol Keluar.
class ProfilView extends StatelessWidget {
  const ProfilView({super.key});

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => ProfilViewModel(context.read<AuthRepository>()),
    child: const _Isi(),
  );
}

class _Isi extends StatelessWidget {
  const _Isi();

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<ProfilViewModel>();
    final p = vm.pengguna;
    final teks = Theme.of(context).textTheme;
    if (p == null) return const SizedBox.shrink();

    return Scaffold(
      appBar: AppBar(title: const Text('Profil')),
      body: SafeArea(
        child: Column(
          children: [
            Expanded(
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  const SizedBox(height: 8),
                  Center(
                    child: CircleAvatar(
                      radius: 40,
                      backgroundColor: AppColors.primarySoft,
                      child: Text(
                        p.inisial,
                        style: teks.titleLarge!.copyWith(
                          color: AppColors.onPrimarySoft,
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  Text(
                    p.nama,
                    textAlign: TextAlign.center,
                    style: teks.titleLarge,
                  ),
                  const SizedBox(height: 8),
                  Center(child: _ChipPeran(p.peran.label)),
                  const SizedBox(height: 24),
                  Card(
                    child: Column(
                      children: [
                        _Baris(label: 'Email', nilai: p.email),
                        const Divider(indent: 16, endIndent: 16),
                        _Baris(label: 'Peran', nilai: p.peran.label),
                        const Divider(indent: 16, endIndent: 16),
                        const _Baris(
                          label: 'Versi aplikasi',
                          nilai: versiAplikasi,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    'Untuk mengubah data akun atau password,\n'
                    'hubungi admin toko.',
                    textAlign: TextAlign.center,
                    style: teks.bodySmall!.copyWith(color: AppColors.muted),
                  ),
                ],
              ),
            ),
            Padding(
              padding: const EdgeInsets.all(16),
              child: OutlinedButton(
                onPressed: vm.sedangKeluar ? null : vm.keluar,
                child: const Text('Keluar'),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _ChipPeran extends StatelessWidget {
  const _ChipPeran(this.label);

  final String label;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
    decoration: BoxDecoration(
      color: AppColors.neutralSoft,
      borderRadius: BorderRadius.circular(999),
    ),
    child: Text(
      label,
      style: Theme.of(context).textTheme.labelSmall!
          .copyWith(color: AppColors.neutral),
    ),
  );
}

class _Baris extends StatelessWidget {
  const _Baris({required this.label, required this.nilai});

  final String label;
  final String nilai;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
      child: Row(
        children: [
          Text(label, style: teks.bodyMedium!.copyWith(color: AppColors.muted)),
          const SizedBox(width: 16),
          Expanded(
            child: Text(
              nilai,
              textAlign: TextAlign.end,
              overflow: TextOverflow.ellipsis,
              style: teks.bodyMedium!.copyWith(fontWeight: FontWeight.w600),
            ),
          ),
        ],
      ),
    );
  }
}
