import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/produk.dart';
import '../../../data/repositories/produk_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../../widgets/kolom_cari.dart';
import '../viewmodel/stok_viewmodel.dart';

/// Layar Stok (wireframe M09, US-19). Tanda berisiko habis untuk pemilik
/// (P04) ditambahkan di M5.
class StokView extends StatelessWidget {
  const StokView({super.key});

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => StokViewModel(
      context.read<ProdukRepository>(),
      context.read<TransaksiRepository>(),
    )..muat(),
    child: const _Isi(),
  );
}

class _Isi extends StatelessWidget {
  const _Isi();

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<StokViewModel>();
    final teks = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(title: const Text('Stok')),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: KolomCari(onChanged: vm.cari),
          ),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
            child: Row(
              children: [
                PopupMenuButton<UrutanStok>(
                  tooltip: 'Urutkan',
                  initialValue: vm.urutan,
                  onSelected: vm.aturUrutan,
                  itemBuilder: (_) => [
                    for (final u in UrutanStok.values)
                      PopupMenuItem(value: u, child: Text(u.label)),
                  ],
                  child: Container(
                    height: 40,
                    padding: const EdgeInsets.only(left: 16, right: 8),
                    decoration: BoxDecoration(
                      color: AppColors.surface,
                      border: Border.all(color: AppColors.border),
                      borderRadius: BorderRadius.circular(999),
                    ),
                    child: Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          vm.urutan.label,
                          style: teks.labelLarge!.copyWith(fontSize: 14),
                        ),
                        const Icon(
                          Icons.arrow_drop_down,
                          color: AppColors.muted,
                        ),
                      ],
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Text(
                    vm.diperbarui == null
                        ? ''
                        : 'Diperbarui ${formatJam(vm.diperbarui!)}',
                    textAlign: TextAlign.end,
                    overflow: TextOverflow.ellipsis,
                    style: teks.bodySmall!.copyWith(color: AppColors.muted),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: !vm.sudahDimuat
                ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
                : RefreshIndicator(
                    onRefresh: vm.muat,
                    child: vm.daftar.isEmpty
                        ? const DaftarKosong('Tidak ada produk yang cocok.')
                        : ListView.separated(
                            physics: const AlwaysScrollableScrollPhysics(),
                            itemCount: vm.daftar.length,
                            separatorBuilder: (_, _) =>
                                const Divider(indent: 16, endIndent: 16),
                            itemBuilder: (_, i) => _Baris(vm.daftar[i]),
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _Baris extends StatelessWidget {
  const _Baris(this.p);

  final StokProduk p;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final habis = p.stok <= 0;
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  p.nama,
                  style: teks.bodyMedium!.copyWith(fontWeight: FontWeight.w600),
                ),
                Text(
                  p.kategori,
                  style: teks.bodySmall!.copyWith(color: AppColors.muted),
                ),
              ],
            ),
          ),
          if (habis)
            const Padding(
              padding: EdgeInsets.only(right: 12),
              child: ChipStatus.habis(),
            ),
          SizedBox(
            width: 48,
            child: Text(
              '${p.stok}',
              textAlign: TextAlign.end,
              style: teks.titleLarge!.copyWith(
                fontWeight: FontWeight.w700,
                color: habis ? AppColors.disabled : AppColors.text,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
