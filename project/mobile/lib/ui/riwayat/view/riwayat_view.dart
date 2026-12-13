import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../struk/view/struk_view.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../viewmodel/riwayat_viewmodel.dart';

/// Layar Riwayat transaksi (wireframe M08 untuk kasir, P05 untuk pemilik).
class RiwayatView extends StatelessWidget {
  const RiwayatView({super.key, required this.pemilik});

  final bool pemilik;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) =>
        RiwayatViewModel(context.read<TransaksiRepository>(), pemilik: pemilik)
          ..muat(),
    child: const _Isi(),
  );
}

class _Isi extends StatelessWidget {
  const _Isi();

  Future<void> _pilihTanggal(BuildContext context, RiwayatViewModel vm) async {
    final dipilih = await showDatePicker(
      context: context,
      initialDate: vm.tanggal,
      firstDate: DateTime(2020),
      lastDate: vm.hariIni,
      helpText: 'Pilih tanggal transaksi',
    );
    if (dipilih != null) vm.pilihTanggal(dipilih);
  }

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<RiwayatViewModel>();
    final teks = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(title: const Text('Riwayat transaksi')),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
            child: Row(
              children: [
                Expanded(
                  flex: 3,
                  child: _TombolPilih(
                    ikon: Icons.calendar_today_outlined,
                    label: vm.pemilik
                        ? formatTanggal(vm.tanggal)
                        : formatTanggalRelatif(vm.tanggal, vm.hariIni),
                    onPressed: () => _pilihTanggal(context, vm),
                  ),
                ),
                if (vm.pemilik) ...[
                  const SizedBox(width: 8),
                  Expanded(flex: 2, child: _PilihKasir(vm)),
                ],
              ],
            ),
          ),
          if (vm.sudahDimuat)
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
              child: Text(
                '${vm.daftar.length} transaksi · ${vm.jumlahLunas} lunas · ${formatRupiah(vm.totalLunas)}',
                style: teks.bodySmall!.copyWith(color: AppColors.muted),
              ),
            ),
          Expanded(
            child: !vm.sudahDimuat || (vm.galat != null && vm.daftar.isEmpty)
                ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
                : RefreshIndicator(
                    onRefresh: vm.muat,
                    child: vm.daftar.isEmpty
                        ? const DaftarKosong(
                            'Belum ada transaksi pada tanggal ini.',
                          )
                        : ListView.separated(
                            physics: const AlwaysScrollableScrollPhysics(),
                            padding: const EdgeInsets.only(bottom: 16),
                            itemCount: vm.daftar.length,
                            separatorBuilder: (_, _) =>
                                const Divider(indent: 16, endIndent: 16),
                            itemBuilder: (_, i) => _Baris(
                              vm.daftar[i],
                              tampilkanKasir: vm.pemilik,
                            ),
                          ),
                  ),
          ),
        ],
      ),
    );
  }
}

class _TombolPilih extends StatelessWidget {
  const _TombolPilih({
    required this.ikon,
    required this.label,
    required this.onPressed,
  });

  final IconData ikon;
  final String label;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => OutlinedButton(
    onPressed: onPressed,
    style: OutlinedButton.styleFrom(
      backgroundColor: AppColors.surface,
      padding: const EdgeInsets.symmetric(horizontal: 12),
    ),
    child: Row(
      children: [
        Icon(ikon, size: 20, color: AppColors.muted),
        const SizedBox(width: 8),
        Expanded(child: Text(label, overflow: TextOverflow.ellipsis)),
        const Icon(Icons.arrow_drop_down, color: AppColors.muted),
      ],
    ),
  );
}

class _PilihKasir extends StatelessWidget {
  const _PilihKasir(this.vm);

  final RiwayatViewModel vm;

  @override
  Widget build(BuildContext context) {
    final nama = vm.kasirId == null
        ? 'Semua kasir'
        : vm.pilihanKasir.where((k) => k.id == vm.kasirId).firstOrNull?.nama ??
              'Kasir';
    return PopupMenuButton<int>(
      tooltip: 'Saring kasir',
      onSelected: (id) => vm.pilihKasir(id == 0 ? null : id),
      itemBuilder: (_) => [
        const PopupMenuItem(value: 0, child: Text('Semua kasir')),
        for (final k in vm.pilihanKasir)
          PopupMenuItem(value: k.id, child: Text(k.nama)),
      ],
      child: IgnorePointer(
        child: _TombolPilih(
          ikon: Icons.person_outline,
          label: nama,
          onPressed: () {},
        ),
      ),
    );
  }
}

class _Baris extends StatelessWidget {
  const _Baris(this.t, {required this.tampilkanKasir});

  final TransaksiRingkas t;
  final bool tampilkanKasir;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final lunas = t.status == StatusTransaksi.lunas;
    final keterangan = [
      formatJam(t.waktu),
      t.metode.label,
      if (tampilkanKasir) t.kasir.nama.split(' ').first,
    ].join(' · ');

    return InkWell(
      onTap: () => Navigator.of(
        context,
      ).push(MaterialPageRoute<void>(builder: (_) => StrukView.riwayat(t.id))),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    t.nomor,
                    style: teks.bodyLarge!.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  const SizedBox(height: 2),
                  Text(
                    keterangan,
                    style: teks.bodySmall!.copyWith(color: AppColors.muted),
                  ),
                ],
              ),
            ),
            Column(
              crossAxisAlignment: CrossAxisAlignment.end,
              children: [
                Text(
                  formatRupiah(t.total),
                  style: teks.bodyLarge!.copyWith(
                    fontWeight: FontWeight.w600,
                    color: lunas ? AppColors.text : AppColors.disabled,
                  ),
                ),
                const SizedBox(height: 4),
                ChipStatus.transaksi(t.status),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
