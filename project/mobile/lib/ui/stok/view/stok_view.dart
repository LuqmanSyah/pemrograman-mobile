import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/prediksi.dart';
import '../../../data/models/produk.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../../data/repositories/produk_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../../widgets/kolom_cari.dart';
import '../viewmodel/stok_viewmodel.dart';

/// Layar Stok (wireframe M09, US-19). Untuk pemilik ([pemilik] true),
/// produk yang berisiko habis sebelum tutup diberi tanda (P04, US-19 KP 2).
class StokView extends StatelessWidget {
  const StokView({super.key, this.pemilik = false});

  final bool pemilik;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => StokViewModel(
      context.read<ProdukRepository>(),
      context.read<TransaksiRepository>(),
      prediksi: pemilik ? context.read<PrediksiRepository>() : null,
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
          if (vm.tampilkanRisiko && vm.jumlahBerisiko > 0)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
              child: Container(
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.dangerSoft,
                  borderRadius: BorderRadius.circular(12),
                ),
                child: Row(
                  children: [
                    const Icon(
                      Icons.warning_amber_rounded,
                      color: AppColors.danger,
                      size: 20,
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        '${vm.jumlahBerisiko} produk berisiko habis sebelum tutup',
                        style: teks.bodyMedium!.copyWith(
                          color: AppColors.danger,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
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
                            itemBuilder: (_, i) => _Baris(
                              vm.daftar[i],
                              risiko: vm.risiko(vm.daftar[i].id),
                            ),
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _Baris extends StatelessWidget {
  const _Baris(this.p, {this.risiko});

  final StokProduk p;

  /// Diisi bila produk berisiko habis sebelum tutup (hanya untuk pemilik).
  final RisikoHabis? risiko;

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
            )
          else if (risiko case final r?)
            Padding(
              padding: const EdgeInsets.only(right: 12),
              child: ChipStatus(
                'Berisiko habis −${-r.selisih}',
                latar: AppColors.dangerSoft,
                teks: AppColors.danger,
              ),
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
