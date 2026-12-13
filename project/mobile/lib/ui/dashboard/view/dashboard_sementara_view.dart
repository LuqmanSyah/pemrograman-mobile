import 'package:flutter/material.dart';

import '../../../core/theme/app_colors.dart';
import '../../riwayat/view/riwayat_view.dart';

/// Tab Dashboard pemilik sementara, sampai Dashboard (P01) dibuat di M5.
///
/// Navigasi bawah pemilik tidak punya tab Riwayat; Riwayat transaksi dibuka
/// dari Dashboard (PRD 9.1). Pintu masuk ini dipertahankan di Dashboard M5.
class DashboardSementaraView extends StatelessWidget {
  const DashboardSementaraView({super.key});

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    return Scaffold(
      appBar: AppBar(title: const Text('Dashboard')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            clipBehavior: Clip.antiAlias,
            child: ListTile(
              minTileHeight: 64,
              leading: const CircleAvatar(
                backgroundColor: AppColors.primarySoft,
                child: Icon(
                  Icons.receipt_long_outlined,
                  color: AppColors.onPrimarySoft,
                ),
              ),
              title: Text('Riwayat transaksi', style: teks.titleMedium),
              subtitle: const Text('Semua transaksi per tanggal dan per kasir'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => const RiwayatView(pemilik: true),
                ),
              ),
            ),
          ),
          const SizedBox(height: 16),
          Text(
            'Ringkasan penjualan, rekomendasi produksi, dan produk berisiko '
            'habis tampil di sini pada tahap M5.',
            textAlign: TextAlign.center,
            style: teks.bodySmall!.copyWith(color: AppColors.muted),
          ),
        ],
      ),
    );
  }
}
