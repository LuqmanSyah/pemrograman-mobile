import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/prediksi.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../riwayat/view/riwayat_view.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../viewmodel/dashboard_viewmodel.dart';

const _namaHari = ['Sen', 'Sel', 'Rab', 'Kam', 'Jum', 'Sab', 'Min'];
const _namaBulan = [
  'Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', //
  'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des',
];

/// "Sen, 14 Des".
String formatHariTanggal(DateTime t) =>
    '${_namaHari[t.weekday - 1]}, ${t.day} ${_namaBulan[t.month - 1]}';

/// Dashboard pemilik (wireframe P01, P06, P07; US-22, US-28).
///
/// [onLihatStok] dan [onLihatPrediksi] memindahkan tab navigasi bawah.
/// Riwayat transaksi dibuka dari sini karena navigasi bawah pemilik tidak
/// punya tab Riwayat (PRD 9.1).
class DashboardView extends StatelessWidget {
  const DashboardView({super.key, this.onLihatStok, this.onLihatPrediksi});

  final VoidCallback? onLihatStok;
  final VoidCallback? onLihatPrediksi;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => DashboardViewModel(
      context.read<PrediksiRepository>(),
      context.read<TransaksiRepository>(),
    )..muat(),
    child: _Isi(onLihatStok: onLihatStok, onLihatPrediksi: onLihatPrediksi),
  );
}

class _Isi extends StatefulWidget {
  const _Isi({this.onLihatStok, this.onLihatPrediksi});

  final VoidCallback? onLihatStok;
  final VoidCallback? onLihatPrediksi;

  @override
  State<_Isi> createState() => _IsiState();
}

class _IsiState extends State<_Isi> {
  late final DashboardViewModel _vm = context.read<DashboardViewModel>();

  @override
  void initState() {
    super.initState();
    _vm.addListener(_galatMuatUlang);
  }

  @override
  void dispose() {
    _vm.removeListener(_galatMuatUlang);
    super.dispose();
  }

  /// Data lama tetap tampil; galat muat ulang cukup sebagai snackbar.
  void _galatMuatUlang() {
    if (_vm.galat != null && _vm.data != null && mounted) {
      tampilkanGalatMuat(context, _vm.galat!, _vm.muat);
    }
  }

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<DashboardViewModel>();
    final teks = Theme.of(context).textTheme;
    final data = vm.data;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Dashboard'),
        actions: [
          if (data != null)
            Padding(
              padding: const EdgeInsets.only(right: 16),
              child: Text(
                formatHariTanggal(data.tanggal),
                style: teks.bodyMedium!.copyWith(color: AppColors.muted),
              ),
            ),
        ],
      ),
      body: switch ((data, vm.galat)) {
        (null, final String galat) => _Galat(galat, onCobaLagi: vm.muat),
        (null, _) => const _Kerangka(),
        (final Dashboard d, _) => RefreshIndicator(
          onRefresh: vm.muat,
          child: ListView(
            physics: const AlwaysScrollableScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 24),
            children: [
              _KartuRingkasan(d),
              const SizedBox(height: 12),
              _GrafikOmzet(d.omzetHarian),
              const SizedBox(height: 24),
              _Judul(
                'Berisiko habis hari ini',
                aksi: 'Lihat stok',
                onAksi: widget.onLihatStok,
              ),
              if (d.berisikoHabis.isEmpty)
                const _Kosong('Tidak ada produk yang diperkirakan habis.')
              else
                for (final r in d.berisikoHabis) _KartuRisiko(r),
              const SizedBox(height: 24),
              _Judul(
                'Rekomendasi produksi besok',
                aksi: 'Lihat semua',
                onAksi: widget.onLihatPrediksi,
              ),
              if (d.rekomendasiBesok.isEmpty)
                const _Kosong('Belum ada prediksi untuk besok.')
              else
                for (final r in d.rekomendasiBesok) _BarisRekomendasi(r),
              const SizedBox(height: 16),
              const _KartuRiwayat(),
            ],
          ),
        ),
      },
    );
  }
}

class _KartuRingkasan extends StatelessWidget {
  const _KartuRingkasan(this.d);

  final Dashboard d;

  @override
  Widget build(BuildContext context) => IntrinsicHeight(
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Expanded(
          child: _Kartu(
            label: 'Omzet hari ini',
            nilai: formatRupiah(d.omzet),
            catatan: d.dataSampai == null
                ? 'belum ada transaksi'
                : 'sampai ${formatJam(d.dataSampai!)}',
          ),
        ),
        const SizedBox(width: 8),
        Expanded(
          child: _Kartu(
            label: 'Transaksi hari ini',
            nilai: formatAngka(d.jumlahTransaksi),
            catatan: '${d.jumlahNonTunai} non-tunai',
          ),
        ),
      ],
    ),
  );
}

class _Kartu extends StatelessWidget {
  const _Kartu({
    required this.label,
    required this.nilai,
    required this.catatan,
  });

  final String label;
  final String nilai;
  final String catatan;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label,
              style: teks.bodySmall!.copyWith(color: AppColors.muted),
            ),
            const SizedBox(height: 4),
            FittedBox(
              fit: BoxFit.scaleDown,
              alignment: Alignment.centerLeft,
              child: Text(
                nilai,
                style: teks.titleLarge!.copyWith(fontWeight: FontWeight.w700),
              ),
            ),
            const SizedBox(height: 2),
            Text(
              catatan,
              style: teks.bodySmall!.copyWith(color: AppColors.muted),
            ),
          ],
        ),
      ),
    );
  }
}

/// Batang omzet 7 hari; hari ini berwarna penuh, hari tanpa penjualan nol.
class _GrafikOmzet extends StatelessWidget {
  const _GrafikOmzet(this.titik);

  final List<TitikOmzet> titik;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final maks = titik.fold<int>(0, (m, t) => t.omzet > m ? t.omzet : m);
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 12, 12, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Omzet 7 hari terakhir', style: teks.titleMedium),
            const SizedBox(height: 12),
            SizedBox(
              height: 160,
              child: Semantics(
                label:
                    'Grafik omzet 7 hari: ${[for (final t in titik) '${_namaHari[t.tanggal.weekday - 1]} ${formatRupiah(t.omzet)}'].join(', ')}',
                child: BarChart(
                  BarChartData(
                    maxY: maks == 0 ? 1 : maks * 1.1,
                    gridData: const FlGridData(show: false),
                    borderData: FlBorderData(show: false),
                    titlesData: FlTitlesData(
                      leftTitles: const AxisTitles(),
                      rightTitles: const AxisTitles(),
                      topTitles: const AxisTitles(),
                      bottomTitles: AxisTitles(
                        sideTitles: SideTitles(
                          showTitles: true,
                          reservedSize: 24,
                          getTitlesWidget: (v, _) => Padding(
                            padding: const EdgeInsets.only(top: 6),
                            child: Text(
                              _namaHari[titik[v.toInt()].tanggal.weekday - 1],
                              style: teks.bodySmall!.copyWith(
                                color: AppColors.muted,
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
                    barTouchData: BarTouchData(
                      touchTooltipData: BarTouchTooltipData(
                        getTooltipColor: (_) => AppColors.dark,
                        getTooltipItem: (g, _, r, _) => BarTooltipItem(
                          formatRupiah(r.toY.round()),
                          teks.bodySmall!.copyWith(color: Colors.white),
                        ),
                      ),
                    ),
                    barGroups: [
                      for (final (i, t) in titik.indexed)
                        BarChartGroupData(
                          x: i,
                          barRods: [
                            BarChartRodData(
                              toY: t.omzet.toDouble(),
                              width: 28,
                              color: i == titik.length - 1
                                  ? AppColors.primary
                                  : AppColors.primarySoft,
                              borderRadius: const BorderRadius.vertical(
                                top: Radius.circular(4),
                              ),
                            ),
                          ],
                        ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Judul extends StatelessWidget {
  const _Judul(this.judul, {required this.aksi, this.onAksi});

  final String judul;
  final String aksi;
  final VoidCallback? onAksi;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 8),
    child: Row(
      children: [
        Expanded(
          child: Text(judul, style: Theme.of(context).textTheme.titleMedium),
        ),
        if (onAksi != null)
          TextButton(
            onPressed: onAksi,
            style: TextButton.styleFrom(
              foregroundColor: AppColors.muted,
              minimumSize: const Size(48, 40),
            ),
            child: Text('$aksi ›'),
          ),
      ],
    ),
  );
}

class _KartuRisiko extends StatelessWidget {
  const _KartuRisiko(this.r);

  final RisikoHabis r;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Card(
      color: AppColors.dangerSoft,
      margin: const EdgeInsets.only(bottom: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Row(
          children: [
            const Icon(Icons.warning_amber_rounded, color: AppColors.danger),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    r.nama,
                    style: teks.bodyMedium!.copyWith(
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                  Text(
                    'Stok ${r.stok} · perkiraan terjual s.d. tutup '
                    '${r.perkiraanTerjual}',
                    style: teks.bodySmall!.copyWith(color: AppColors.muted),
                  ),
                ],
              ),
            ),
            Text(
              '−${-r.selisih}',
              style: teks.titleLarge!.copyWith(
                fontWeight: FontWeight.w700,
                color: AppColors.danger,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _BarisRekomendasi extends StatelessWidget {
  const _BarisRekomendasi(this.r);

  final Rekomendasi r;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12),
      decoration: const BoxDecoration(
        border: Border(bottom: BorderSide(color: AppColors.border)),
      ),
      child: Row(
        children: [
          Expanded(child: Text(r.nama, style: teks.bodyLarge)),
          if (r.metode.pembanding)
            const Padding(
              padding: EdgeInsets.only(right: 8),
              child: ChipStatus(
                'pembanding',
                latar: AppColors.neutralSoft,
                teks: AppColors.neutral,
              ),
            ),
          Text(
            '${r.jumlah} pcs',
            style: teks.bodyLarge!.copyWith(fontWeight: FontWeight.w700),
          ),
        ],
      ),
    );
  }
}

class _KartuRiwayat extends StatelessWidget {
  const _KartuRiwayat();

  @override
  Widget build(BuildContext context) => Card(
    margin: EdgeInsets.zero,
    clipBehavior: Clip.antiAlias,
    child: ListTile(
      minTileHeight: 56,
      leading: const Icon(
        Icons.receipt_long_outlined,
        color: AppColors.onPrimarySoft,
      ),
      title: Text(
        'Riwayat transaksi',
        style: Theme.of(context).textTheme.titleMedium,
      ),
      subtitle: const Text('Semua kasir, per tanggal'),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => const RiwayatView(pemilik: true),
        ),
      ),
    ),
  );
}

class _Kosong extends StatelessWidget {
  const _Kosong(this.pesan);

  final String pesan;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 8),
    child: Text(
      pesan,
      style: Theme.of(context).textTheme.bodyMedium!
          .copyWith(color: AppColors.muted),
    ),
  );
}

/// Galat sebelum data pertama ada (wireframe P07).
class _Galat extends StatelessWidget {
  const _Galat(this.pesan, {required this.onCobaLagi});

  final String pesan;
  final VoidCallback onCobaLagi;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.error_outline, size: 48, color: AppColors.muted),
            const SizedBox(height: 16),
            Text('Data tidak dapat dimuat', style: teks.titleMedium),
            const SizedBox(height: 4),
            Text(
              pesan,
              textAlign: TextAlign.center,
              style: teks.bodyMedium!.copyWith(color: AppColors.muted),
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

/// Kerangka abu-abu selama data pertama dimuat (wireframe P06).
class _Kerangka extends StatelessWidget {
  const _Kerangka();

  @override
  Widget build(BuildContext context) {
    Widget kotak(double tinggi, {double? lebar}) => Container(
      height: tinggi,
      width: lebar,
      decoration: BoxDecoration(
        color: AppColors.neutralSoft,
        borderRadius: BorderRadius.circular(12),
      ),
    );
    return Semantics(
      label: 'Memuat dashboard',
      child: ListView(
        physics: const NeverScrollableScrollPhysics(),
        padding: const EdgeInsets.all(16),
        children: [
          Row(
            children: [
              Expanded(child: kotak(88)),
              const SizedBox(width: 8),
              Expanded(child: kotak(88)),
            ],
          ),
          const SizedBox(height: 12),
          kotak(200),
          const SizedBox(height: 24),
          Align(alignment: Alignment.centerLeft, child: kotak(20, lebar: 180)),
          const SizedBox(height: 12),
          kotak(60),
          const SizedBox(height: 8),
          kotak(60),
        ],
      ),
    );
  }
}
