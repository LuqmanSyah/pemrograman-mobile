import 'dart:math' as math;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../data/models/prediksi.dart';
import '../../../data/repositories/prediksi_repository.dart';
import '../../dashboard/view/dashboard_view.dart' show formatHariTanggal;
import '../../widgets/keadaan_layar.dart';
import '../viewmodel/prediksi_viewmodel.dart';

/// Detail prediksi satu produk (wireframe P03, US-20 KP 2): grafik 4 minggu
/// aktual disambung 7 hari prediksi, lalu tabel prediksi dan rekomendasi.
class DetailPrediksiView extends StatelessWidget {
  const DetailPrediksiView({
    super.key,
    required this.produkId,
    required this.nama,
  });

  final int produkId;
  final String nama;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) =>
        DetailPrediksiViewModel(context.read<PrediksiRepository>(), produkId)
          ..muat(),
    child: _Isi(nama),
  );
}

class _Isi extends StatelessWidget {
  const _Isi(this.nama);

  final String nama;

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<DetailPrediksiViewModel>();
    final g = vm.grafik;
    final teks = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: Text(nama)),
      body: g == null
          ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
          : RefreshIndicator(
              onRefresh: vm.muat,
              child: ListView(
                physics: const AlwaysScrollableScrollPhysics(),
                padding: const EdgeInsets.all(16),
                children: [
                  if (g.metode != null)
                    Align(
                      alignment: Alignment.centerLeft,
                      child: Chip(
                        label: Text(
                          g.metode!.pembanding
                              ? 'Pembanding: ${g.metode!.label}'
                              : 'Model LightGBM'
                                    '${g.wape == null ? '' : ' · WAPE ${(g.wape! * 100).round()}%'}',
                        ),
                        visualDensity: VisualDensity.compact,
                      ),
                    ),
                  const SizedBox(height: 8),
                  Card(
                    margin: EdgeInsets.zero,
                    child: Padding(
                      padding: const EdgeInsets.fromLTRB(12, 12, 16, 8),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '4 minggu terakhir + 7 hari ke depan',
                            style: teks.titleMedium,
                          ),
                          const SizedBox(height: 4),
                          const _Legenda(),
                          const SizedBox(height: 12),
                          SizedBox(height: 200, child: _Grafik(g)),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 12),
                  _TabelPrediksi(g.prediksi),
                ],
              ),
            ),
    );
  }
}

class _Legenda extends StatelessWidget {
  const _Legenda();

  @override
  Widget build(BuildContext context) {
    final gaya = Theme.of(context).textTheme.bodySmall!
        .copyWith(color: AppColors.muted);
    Widget garis(Color warna, {bool putus = false}) => SizedBox(
      width: 20,
      child: putus
          ? Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                for (var i = 0; i < 3; i++)
                  Container(width: 4, height: 2, color: warna),
              ],
            )
          : Container(height: 2, color: warna),
    );
    return Row(
      children: [
        garis(AppColors.neutral),
        const SizedBox(width: 4),
        Text('Aktual', style: gaya),
        const SizedBox(width: 16),
        garis(AppColors.primary, putus: true),
        const SizedBox(width: 4),
        Text('Prediksi', style: gaya),
      ],
    );
  }
}

/// Garis aktual (padat) dan prediksi (putus-putus) pada sumbu x yang sama;
/// garis vertikal menandai hari ini. Hari tutup menjadi celah.
class _Grafik extends StatelessWidget {
  const _Grafik(this.g);

  final GrafikPrediksi g;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final n = g.aktual.length;
    final aktual = [
      for (final (i, a) in g.aktual.indexed)
        a.unit == null
            ? FlSpot.nullSpot
            : FlSpot(i.toDouble(), a.unit!.toDouble()),
    ];
    final prediksi = [
      for (final (i, p) in g.prediksi.indexed)
        p.nilai == null
            ? FlSpot.nullSpot
            : FlSpot((n + i).toDouble(), p.nilai!),
    ];
    final semua = [...aktual, ...prediksi].where((s) => s != FlSpot.nullSpot);
    final maks = semua.fold(1.0, (m, s) => math.max(m, s.y));
    final akhir = (n + g.prediksi.length - 1).toDouble();
    // Sumbu Y berhenti di kelipatan langkah yang "bulat" (1, 2, 5 × 10^k)
    // agar label teratas tidak berupa angka pecahan seperti 336.8.
    final langkah = _langkahBulat(maks * 1.15 / 4);
    final atas = (maks * 1.15 / langkah).ceil() * langkah;

    String label(double x) {
      final i = x.round();
      if (i == n) return 'hari ini';
      final t = i < n ? g.aktual[i].tanggal : g.prediksi[i - n].tanggal;
      return formatHariTanggal(t).split(', ').last;
    }

    return Semantics(
      label:
          'Grafik penjualan ${g.nama}: ${n ~/ 7} minggu aktual dan '
          '${g.prediksi.length} hari prediksi',
      child: LineChart(
        LineChartData(
          minX: 0,
          maxX: akhir,
          minY: 0,
          maxY: atas,
          gridData: const FlGridData(show: false),
          borderData: FlBorderData(show: false),
          lineTouchData: const LineTouchData(enabled: false),
          extraLinesData: ExtraLinesData(
            verticalLines: [
              VerticalLine(
                x: n.toDouble(),
                color: AppColors.border,
                strokeWidth: 1,
              ),
            ],
          ),
          titlesData: FlTitlesData(
            topTitles: const AxisTitles(),
            // Ruang kosong di kanan agar label tanggal terakhir dan titik
            // prediksi terakhir tidak terpotong tepi kartu.
            rightTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 24,
                getTitlesWidget: (_, _) => const SizedBox.shrink(),
              ),
            ),
            leftTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 32,
                interval: langkah,
                getTitlesWidget: (v, meta) => Text(
                  meta.formattedValue,
                  style: teks.labelSmall!.copyWith(color: AppColors.muted),
                ),
              ),
            ),
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 22,
                interval: 1,
                getTitlesWidget: (v, meta) {
                  final i = v.round();
                  // Hanya awal, hari ini, dan akhir agar tidak bertumpuk.
                  if (i != 0 && i != n && i != akhir.round()) {
                    return const SizedBox.shrink();
                  }
                  return SideTitleWidget(
                    meta: meta,
                    space: 4,
                    child: Text(
                      label(v),
                      style: teks.labelSmall!.copyWith(color: AppColors.muted),
                    ),
                  );
                },
              ),
            ),
          ),
          lineBarsData: [
            LineChartBarData(
              spots: aktual,
              color: AppColors.neutral,
              barWidth: 2,
              dotData: const FlDotData(show: false),
            ),
            LineChartBarData(
              spots: prediksi,
              color: AppColors.primary,
              barWidth: 2,
              dashArray: const [6, 4],
              // Titik kecil agar garis putus-putus tetap terlihat di antaranya.
              dotData: FlDotData(
                getDotPainter: (_, _, _, _) => FlDotCirclePainter(
                  radius: 3,
                  color: AppColors.primary,
                  strokeWidth: 0,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _TabelPrediksi extends StatelessWidget {
  const _TabelPrediksi(this.hari);

  final List<TitikPrediksi> hari;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final kepala = teks.bodySmall!.copyWith(color: AppColors.muted);
    Widget baris(List<Widget> sel, {Color? latar}) => Container(
      color: latar,
      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
      child: Row(
        children: [
          Expanded(flex: 3, child: sel[0]),
          Expanded(
            flex: 2,
            child: Align(alignment: Alignment.centerRight, child: sel[1]),
          ),
          Expanded(
            flex: 3,
            child: Align(alignment: Alignment.centerRight, child: sel[2]),
          ),
        ],
      ),
    );
    return Card(
      margin: EdgeInsets.zero,
      clipBehavior: Clip.antiAlias,
      child: Column(
        children: [
          baris([
            Text('Hari', style: kepala),
            Text('Prediksi', style: kepala),
            Text('Rekomendasi', style: kepala),
          ], latar: AppColors.background),
          for (final h in hari) ...[
            const Divider(height: 1),
            baris([
              Text(
                formatHariTanggal(h.tanggal),
                style: teks.bodyMedium!.copyWith(
                  color: h.tutup ? AppColors.disabled : null,
                ),
              ),
              Text(
                h.tutup ? 'Tutup' : '${h.nilai?.round() ?? '–'}',
                style: teks.bodyMedium!.copyWith(
                  color: h.tutup ? AppColors.disabled : null,
                ),
              ),
              Text(
                h.rekomendasi == null ? '–' : '${h.rekomendasi}',
                style: teks.bodyMedium!.copyWith(
                  fontWeight: FontWeight.w700,
                  color: h.rekomendasi == null ? AppColors.disabled : null,
                ),
              ),
            ]),
          ],
        ],
      ),
    );
  }
}

/// Langkah sumbu terdekat ke atas dari [kasar] dengan bentuk 1, 2, atau 5 × 10^k.
double _langkahBulat(double kasar) {
  if (kasar <= 1) return 1;
  final pangkat = math
      .pow(10, (math.log(kasar) / math.ln10).floor())
      .toDouble();
  for (final f in const [1, 2, 5, 10]) {
    if (f * pangkat >= kasar) return f * pangkat;
  }
  return 10 * pangkat;
}
