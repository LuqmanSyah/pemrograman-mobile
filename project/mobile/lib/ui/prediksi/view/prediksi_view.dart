import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../data/models/prediksi.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../dashboard/view/dashboard_view.dart' show formatHariTanggal;
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../viewmodel/prediksi_viewmodel.dart';
import 'detail_prediksi_view.dart';

/// Label "pembanding" untuk produk yang tidak memakai model (US-20 KP 3).
class ChipPembanding extends StatelessWidget {
  const ChipPembanding({super.key});

  @override
  Widget build(BuildContext context) => const ChipStatus(
    'pembanding',
    latar: AppColors.neutralSoft,
    teks: AppColors.neutral,
  );
}

/// Layar Prediksi pemilik (wireframe P02; US-20, US-21).
class PrediksiView extends StatelessWidget {
  const PrediksiView({super.key});

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) =>
        PrediksiViewModel(context.read<PrediksiRepository>())..muat(),
    child: const _Isi(),
  );
}

class _Isi extends StatelessWidget {
  const _Isi();

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<PrediksiViewModel>();
    return Scaffold(
      appBar: AppBar(title: const Text('Prediksi')),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: SegmentedButton<TabPrediksi>(
              showSelectedIcon: false,
              segments: const [
                ButtonSegment(
                  value: TabPrediksi.rekomendasi,
                  label: Text('Rekomendasi'),
                ),
                ButtonSegment(
                  value: TabPrediksi.tujuhHari,
                  label: Text('Prediksi 7 hari'),
                ),
              ],
              selected: {vm.tab},
              onSelectionChanged: (s) => vm.pilihTab(s.first),
            ),
          ),
          Expanded(
            child: switch (vm.tab) {
              TabPrediksi.rekomendasi => const _TabRekomendasi(),
              TabPrediksi.tujuhHari => const _TabTujuhHari(),
            },
          ),
        ],
      ),
    );
  }
}

void _bukaDetail(BuildContext context, int produkId, String nama) {
  Navigator.of(context).push(
    MaterialPageRoute<void>(
      builder: (_) => DetailPrediksiView(produkId: produkId, nama: nama),
    ),
  );
}

class _TabRekomendasi extends StatelessWidget {
  const _TabRekomendasi();

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<PrediksiViewModel>();
    final teks = Theme.of(context).textTheme;
    final data = vm.rekomendasi;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
          child: Wrap(
            spacing: 8,
            children: [
              for (final h in HariRekomendasi.values)
                ChoiceChip(
                  label: Text(
                    '${h == HariRekomendasi.hariIni ? 'Hari ini' : 'Besok'}, '
                    '${formatHariTanggal(vm.tanggal(h))}',
                  ),
                  selected: vm.hari == h,
                  onSelected: (_) => vm.pilihHari(h),
                ),
            ],
          ),
        ),
        if (data != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 4),
            child: Text(
              '${data.versiModel == null ? 'Belum ada model aktif' : 'Model aktif ${data.versiModel} (LightGBM)'}'
              ' · faktor pengaman k = '
              '${data.faktorPengaman.toStringAsFixed(2).replaceAll('.', ',')}',
              style: teks.bodySmall!.copyWith(color: AppColors.muted),
            ),
          ),
        Expanded(
          child: data == null
              ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
              : RefreshIndicator(
                  onRefresh: vm.muat,
                  child: data.rekomendasi.isEmpty
                      ? const DaftarKosong(
                          'Belum ada prediksi untuk tanggal ini, atau toko tutup.',
                        )
                      : ListView.separated(
                          physics: const AlwaysScrollableScrollPhysics(),
                          itemCount: data.rekomendasi.length,
                          separatorBuilder: (_, _) =>
                              const Divider(indent: 16, endIndent: 16),
                          itemBuilder: (context, i) =>
                              _BarisRekomendasi(data.rekomendasi[i]),
                        ),
                ),
        ),
      ],
    );
  }
}

class _BarisRekomendasi extends StatelessWidget {
  const _BarisRekomendasi(this.r);

  final Rekomendasi r;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return InkWell(
      onTap: () => _bukaDetail(context, r.produkId, r.nama),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 8,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        r.nama,
                        style: teks.bodyLarge!.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      if (r.metode.pembanding) const ChipPembanding(),
                    ],
                  ),
                  const SizedBox(height: 2),
                  Text(
                    'Prediksi ${r.prediksiBulat} + pengaman ${r.pengaman} '
                    '− stok layak ${r.stokLayakJual}',
                    style: teks.bodySmall!.copyWith(color: AppColors.muted),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  '${r.jumlah}',
                  style: teks.titleLarge!.copyWith(
                    fontWeight: FontWeight.w700,
                    color: r.jumlah == 0 ? AppColors.disabled : AppColors.text,
                  ),
                ),
                Text(
                  'pcs',
                  style: teks.bodySmall!.copyWith(color: AppColors.muted),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _TabTujuhHari extends StatelessWidget {
  const _TabTujuhHari();

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<PrediksiViewModel>();
    final daftar = vm.tujuhHari;
    if (daftar == null) {
      return KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat);
    }
    return RefreshIndicator(
      onRefresh: vm.muat,
      child: daftar.isEmpty
          ? const DaftarKosong('Belum ada prediksi.')
          : ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.only(top: 8),
              itemCount: daftar.length,
              separatorBuilder: (_, _) =>
                  const Divider(indent: 16, endIndent: 16),
              itemBuilder: (context, i) => _BarisTujuhHari(daftar[i]),
            ),
    );
  }
}

class _BarisTujuhHari extends StatelessWidget {
  const _BarisTujuhHari(this.p);

  final PrediksiProduk p;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return InkWell(
      onTap: () => _bukaDetail(context, p.produkId, p.nama),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Wrap(
                    spacing: 8,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      Text(
                        p.nama,
                        style: teks.bodyLarge!.copyWith(
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      if (p.metode.pembanding) const ChipPembanding(),
                    ],
                  ),
                ),
                Text(
                  '${p.total.round()} pcs / 7 hari',
                  style: teks.bodyMedium!.copyWith(fontWeight: FontWeight.w600),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Row(
              children: [
                for (final h in p.hari)
                  Expanded(
                    child: Column(
                      children: [
                        Text(
                          formatHariTanggal(h.tanggal).split(',').first,
                          style: teks.labelSmall!.copyWith(
                            color: AppColors.muted,
                          ),
                        ),
                        Text(
                          h.tutup ? '–' : '${h.nilai?.round() ?? '–'}',
                          style: teks.bodyMedium!.copyWith(
                            color: h.tutup ? AppColors.disabled : null,
                          ),
                        ),
                      ],
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
