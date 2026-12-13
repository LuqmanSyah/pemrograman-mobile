import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../pembayaran/view/pembayaran_view.dart';
import '../viewmodel/keranjang_viewmodel.dart';

/// Membuka lembar keranjang (wireframe M03). Lembar bawah adalah route di
/// atas Shell, jadi ViewModel keranjang diteruskan dengan `.value`.
Future<void> bukaKeranjang(BuildContext context) {
  final keranjang = context.read<KeranjangViewModel>();
  final navigator = Navigator.of(context);
  // Tutup papan ketik pencarian; kalau tidak, fokus kembali ke kolom cari
  // (dan papan ketik muncul lagi) setelah lembar atau struk ditutup.
  FocusManager.instance.primaryFocus?.unfocus();
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (_) => ChangeNotifierProvider.value(
      value: keranjang,
      child: _LembarKeranjang(
        onBayar: () {
          navigator.pop();
          bukaPembayaran(navigator, keranjang);
        },
      ),
    ),
  );
}

class _LembarKeranjang extends StatelessWidget {
  const _LembarKeranjang({required this.onBayar});

  final VoidCallback onBayar;

  Future<void> _kosongkan(BuildContext context) async {
    final ya = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Kosongkan keranjang?'),
        content: const Text('Semua item di keranjang akan dihapus.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx, false),
            child: const Text('Batal'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, true),
            style: TextButton.styleFrom(foregroundColor: AppColors.danger),
            child: const Text('Kosongkan'),
          ),
        ],
      ),
    );
    if (ya == true && context.mounted) {
      context.read<KeranjangViewModel>().kosongkan();
    }
  }

  @override
  Widget build(BuildContext context) {
    final k = context.watch<KeranjangViewModel>();
    final teks = Theme.of(context).textTheme;

    // Item terakhir dihapus: lembar ditutup.
    if (k.kosong) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (context.mounted) Navigator.of(context).maybePop();
      });
      return const SizedBox(height: 120);
    }

    return ConstrainedBox(
      constraints: BoxConstraints(
        maxHeight: MediaQuery.sizeOf(context).height * 0.8,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 8, 4),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    'Keranjang · ${k.jumlahUnit} item',
                    style: teks.titleLarge,
                  ),
                ),
                TextButton(
                  onPressed: () => _kosongkan(context),
                  style: TextButton.styleFrom(foregroundColor: AppColors.muted),
                  child: const Text('Kosongkan'),
                ),
              ],
            ),
          ),
          Flexible(
            child: ListView.separated(
              shrinkWrap: true,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              itemCount: k.item.length,
              separatorBuilder: (_, _) => const Divider(),
              itemBuilder: (_, i) => BarisKeranjang(k.item[i]),
            ),
          ),
          const Divider(indent: 16, endIndent: 16),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
            child: Row(
              children: [
                Expanded(child: Text('Total', style: teks.titleMedium)),
                Text(
                  formatRupiah(k.total),
                  style: teks.displaySmall!.copyWith(fontSize: 24),
                ),
              ],
            ),
          ),
          Padding(
            // useSafeArea hanya menjaga sisi atas; beri jarak dari bilah
            // navigasi gestur di bawah.
            padding: EdgeInsets.fromLTRB(
              16,
              8,
              16,
              16 + MediaQuery.paddingOf(context).bottom,
            ),
            child: FilledButton(
              onPressed: k.bisaBayar ? onBayar : null,
              child: Text(
                k.adaMasalah
                    ? 'Periksa stok keranjang'
                    : 'Bayar ${formatRupiah(k.total)}',
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Baris keranjang dengan stepper jumlah (panduan gaya). Kurang di jumlah 1
/// menghapus item; tambah nonaktif bila sudah sama dengan stok (US-07 KP 3).
class BarisKeranjang extends StatelessWidget {
  const BarisKeranjang(this.item, {super.key});

  final ItemKeranjang item;

  Future<void> _ketikJumlah(BuildContext context) async {
    final vm = context.read<KeranjangViewModel>();
    final ctrl = TextEditingController(text: '${item.jumlah}');
    final jumlah = await showDialog<int>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(item.produk.nama),
        content: TextField(
          controller: ctrl,
          autofocus: true,
          keyboardType: TextInputType.number,
          inputFormatters: [
            FilteringTextInputFormatter.digitsOnly,
            LengthLimitingTextInputFormatter(4),
          ],
          decoration: InputDecoration(
            helperText:
                'Stok tersedia ${item.produk.stok}. Isi 0 untuk menghapus.',
          ),
          onSubmitted: (v) => Navigator.pop(ctx, bacaAngka(v)),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(ctx),
            child: const Text('Batal'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(ctx, bacaAngka(ctrl.text)),
            child: const Text('Simpan'),
          ),
        ],
      ),
    );
    ctrl.dispose();
    if (jumlah == null || !context.mounted) return;
    final galat = vm.aturJumlah(item.produk.id, jumlah);
    if (galat != null) {
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(galat)));
    }
  }

  @override
  Widget build(BuildContext context) {
    final vm = context.read<KeranjangViewModel>();
    final teks = Theme.of(context).textTheme;
    final p = item.produk;
    final masalah = !item.dijual
        ? 'Tidak dijual lagi'
        : item.jumlah > p.stok
        ? (p.stok == 0 ? 'Stok habis' : 'Stok tersisa ${p.stok}')
        : null;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 10),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  p.nama,
                  style: teks.bodyLarge!.copyWith(fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: 2),
                Text(
                  '${formatRupiah(p.harga)} × ${item.jumlah}',
                  style: teks.bodySmall!.copyWith(color: AppColors.muted),
                ),
                if (masalah != null)
                  Text(
                    masalah,
                    style: teks.bodySmall!.copyWith(
                      color: AppColors.danger,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
              ],
            ),
          ),
          Text(
            formatRupiah(item.subtotal),
            style: teks.bodyMedium!.copyWith(fontWeight: FontWeight.w600),
          ),
          const SizedBox(width: 8),
          _TombolStepper(
            ikon: item.jumlah == 1 ? Icons.delete_outline : Icons.remove,
            label: item.jumlah == 1 ? 'Hapus ${p.nama}' : 'Kurangi ${p.nama}',
            onPressed: () => vm.kurangi(p.id),
          ),
          InkWell(
            onTap: () => _ketikJumlah(context),
            borderRadius: BorderRadius.circular(8),
            child: SizedBox(
              width: 40,
              height: 48,
              child: Center(
                child: Text(
                  '${item.jumlah}',
                  semanticsLabel: 'Jumlah ${item.jumlah}, ketuk untuk mengetik',
                  style: teks.titleMedium!.copyWith(
                    color: item.bermasalah ? AppColors.danger : AppColors.text,
                  ),
                ),
              ),
            ),
          ),
          _TombolStepper(
            ikon: Icons.add,
            label: 'Tambah ${p.nama}',
            utama: true,
            onPressed: item.dijual && item.jumlah < p.stok
                ? () => vm.tambah(p)
                : null,
          ),
        ],
      ),
    );
  }
}

class _TombolStepper extends StatelessWidget {
  const _TombolStepper({
    required this.ikon,
    required this.label,
    required this.onPressed,
    this.utama = false,
  });

  final IconData ikon;
  final String label;
  final VoidCallback? onPressed;
  final bool utama;

  @override
  Widget build(BuildContext context) => IconButton(
    tooltip: label,
    onPressed: onPressed,
    icon: Icon(ikon, size: 20),
    style: IconButton.styleFrom(
      fixedSize: const Size(36, 36),
      minimumSize: const Size(36, 36),
      tapTargetSize: MaterialTapTargetSize.padded,
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(8)),
      backgroundColor: utama ? AppColors.primary : AppColors.surface,
      foregroundColor: utama ? Colors.white : AppColors.text,
      disabledBackgroundColor: AppColors.neutralSoft,
      disabledForegroundColor: AppColors.disabled,
      side: utama ? null : const BorderSide(color: AppColors.border),
    ),
  );
}
