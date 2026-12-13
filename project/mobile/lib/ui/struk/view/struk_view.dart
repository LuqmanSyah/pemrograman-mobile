import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/keadaan_layar.dart';
import '../viewmodel/struk_viewmodel.dart';

/// Layar Struk (wireframe M07, US-09).
///
/// - [StrukView.baru]: setelah pembayaran (layar ke-3, NFR-10). Keranjang
///   sudah dikosongkan; Transaksi baru dan Kembali sama-sama ke katalog.
/// - [StrukView.riwayat]: dibuka dari Riwayat (US-10 KP 4), dimuat dari server.
class StrukView extends StatelessWidget {
  StrukView.baru(Struk this.struk, {super.key})
    : transaksiId = struk.id,
      baru = true;

  const StrukView.riwayat(this.transaksiId, {super.key})
    : struk = null,
      baru = false;

  final Struk? struk;
  final int transaksiId;
  final bool baru;

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) {
      final vm = StrukViewModel(
        context.read<TransaksiRepository>(),
        transaksiId: transaksiId,
        struk: struk,
      );
      if (struk == null) vm.muat();
      return vm;
    },
    child: _Isi(baru: baru),
  );
}

class _Isi extends StatelessWidget {
  const _Isi({required this.baru});

  final bool baru;

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<StrukViewModel>();
    final struk = vm.struk;
    final teks = Theme.of(context).textTheme;

    return Scaffold(
      appBar: AppBar(
        title: Text(baru ? 'Struk' : (struk?.nomor ?? 'Struk')),
        automaticallyImplyLeading: !baru,
      ),
      body: SafeArea(
        child: struk == null
            ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
            : Column(
                children: [
                  Expanded(
                    child: ListView(
                      padding: const EdgeInsets.all(16),
                      children: [
                        if (baru) ...[
                          const Center(
                            child: CircleAvatar(
                              radius: 24,
                              backgroundColor: AppColors.success,
                              child: Icon(Icons.check, color: Colors.white),
                            ),
                          ),
                          const SizedBox(height: 12),
                          Text(
                            'Transaksi berhasil',
                            textAlign: TextAlign.center,
                            style: teks.titleLarge,
                          ),
                          const SizedBox(height: 16),
                        ],
                        KartuStruk(struk),
                      ],
                    ),
                  ),
                  if (baru)
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                      child: SizedBox(
                        width: double.infinity,
                        child: FilledButton(
                          onPressed: () => Navigator.of(context).pop(),
                          child: const Text('Transaksi baru'),
                        ),
                      ),
                    ),
                ],
              ),
      ),
    );
  }
}

/// Isi struk (US-09 KP 1).
class KartuStruk extends StatelessWidget {
  const KartuStruk(this.struk, {super.key});

  final Struk struk;

  @override
  Widget build(BuildContext context) {
    final teks = Theme.of(context).textTheme;
    final kecil = teks.bodyMedium!.copyWith(color: AppColors.muted);
    final tebal = teks.bodyMedium!.copyWith(fontWeight: FontWeight.w600);

    Widget baris(String label, String nilai, {TextStyle? gayaNilai}) => Padding(
      padding: const EdgeInsets.symmetric(vertical: 3),
      child: Row(
        children: [
          Text(label, style: kecil),
          const SizedBox(width: 16),
          Expanded(
            child: Text(
              nilai,
              textAlign: TextAlign.end,
              style: gayaNilai ?? tebal,
            ),
          ),
        ],
      ),
    );

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Toko Roti Senja',
              textAlign: TextAlign.center,
              style: teks.titleMedium,
            ),
            if (struk.status != StatusTransaksi.lunas) ...[
              const SizedBox(height: 8),
              Center(child: ChipStatus.transaksi(struk.status)),
            ],
            const SizedBox(height: 12),
            baris('No.', struk.nomor),
            baris('Waktu', formatWaktu(struk.waktu)),
            baris('Kasir', struk.kasir.nama),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 10),
              child: Divider(),
            ),
            for (final i in struk.item)
              Padding(
                padding: const EdgeInsets.symmetric(vertical: 5),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(i.nama, style: tebal),
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            '${i.jumlah} × ${formatRupiah(i.harga)}',
                            style: kecil,
                          ),
                        ),
                        Text(formatRupiah(i.subtotal), style: tebal),
                      ],
                    ),
                  ],
                ),
              ),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 10),
              child: Divider(),
            ),
            Row(
              children: [
                Expanded(child: Text('Total', style: teks.titleMedium)),
                Text(
                  formatRupiah(struk.total),
                  style: teks.titleMedium!.copyWith(fontSize: 18),
                ),
              ],
            ),
            const SizedBox(height: 8),
            baris('Metode', struk.metode.label),
            if (struk.uangDiterima != null)
              baris('Diterima', formatRupiah(struk.uangDiterima!)),
            if (struk.kembalian != null)
              baris('Kembalian', formatRupiah(struk.kembalian!)),
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 10),
              child: Divider(),
            ),
            Text(
              'Terima kasih sudah berbelanja',
              textAlign: TextAlign.center,
              style: kecil,
            ),
          ],
        ),
      ),
    );
  }
}
