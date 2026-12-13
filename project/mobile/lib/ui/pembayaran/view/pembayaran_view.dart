import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/transaksi.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../kasir/viewmodel/keranjang_viewmodel.dart';
import '../../struk/view/struk_view.dart';
import '../../widgets/banner_galat.dart';
import '../../widgets/isian_berlabel.dart';
import '../viewmodel/pembayaran_viewmodel.dart';

/// Membuka layar Pembayaran di atas Shell (layar ke-2 dari 3, NFR-10).
Future<void> bukaPembayaran(
  NavigatorState navigator,
  KeranjangViewModel keranjang,
) => navigator.push(
  MaterialPageRoute<void>(
    builder: (context) => ChangeNotifierProvider(
      create: (context) =>
          PembayaranViewModel(context.read<TransaksiRepository>(), keranjang),
      child: const PembayaranView(),
    ),
  ),
);

/// Layar Pembayaran tunai (wireframe M04, US-08).
class PembayaranView extends StatefulWidget {
  const PembayaranView({super.key});

  @override
  State<PembayaranView> createState() => _PembayaranViewState();
}

class _PembayaranViewState extends State<PembayaranView> {
  final _uang = TextEditingController();

  @override
  void dispose() {
    _uang.dispose();
    super.dispose();
  }

  void _pilihCepat(PembayaranViewModel vm, int nilai) {
    vm.aturUang(nilai);
    _uang.text = formatAngka(nilai);
  }

  Future<void> _selesaikan(PembayaranViewModel vm) async {
    FocusScope.of(context).unfocus();
    final struk = await vm.selesaikan();
    if (struk == null || !mounted) return;
    // Layar ke-3: struk menggantikan pembayaran, sehingga Kembali menuju katalog.
    await Navigator.of(context).pushReplacement(
      MaterialPageRoute<void>(builder: (_) => StrukView.baru(struk)),
    );
  }

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<PembayaranViewModel>();
    final teks = Theme.of(context).textTheme;
    final uangKurang = vm.uangDiterima > 0 && !vm.uangCukup;

    // Selama request berjalan layar tidak bisa ditutup, agar struk tidak
    // hilang bila transaksi ternyata berhasil.
    return PopScope(
      canPop: !vm.sedangMengirim,
      child: Scaffold(
        appBar: AppBar(title: const Text('Pembayaran')),
        body: SafeArea(
          child: Column(
            children: [
              Expanded(
                child: ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    Container(
                      padding: const EdgeInsets.all(16),
                      decoration: BoxDecoration(
                        color: AppColors.neutralSoft,
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            'Total belanja · ${vm.jumlahUnit} item',
                            style: teks.bodyMedium!.copyWith(
                              color: AppColors.muted,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            formatRupiah(vm.total),
                            style: teks.displaySmall,
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 20),
                    IsianBerlabel(
                      label: 'Metode pembayaran',
                      child: SegmentedButton<MetodeBayar>(
                        segments: const [
                          ButtonSegment(
                            value: MetodeBayar.tunai,
                            label: Text('Tunai'),
                          ),
                          ButtonSegment(
                            value: MetodeBayar.nonTunai,
                            label: Text('Non-tunai'),
                            enabled: false,
                            tooltip: 'Pembayaran non-tunai belum tersedia',
                          ),
                        ],
                        selected: const {MetodeBayar.tunai},
                        showSelectedIcon: false,
                        onSelectionChanged: (_) {},
                      ),
                    ),
                    const SizedBox(height: 20),
                    IsianBerlabel(
                      label: 'Uang diterima',
                      child: TextField(
                        controller: _uang,
                        keyboardType: TextInputType.number,
                        style: teks.titleLarge,
                        inputFormatters: [
                          FilteringTextInputFormatter.digitsOnly,
                          LengthLimitingTextInputFormatter(10),
                          _FormatRibuan(),
                        ],
                        decoration: InputDecoration(
                          prefixText: 'Rp',
                          prefixStyle: teks.titleLarge,
                          hintText: '0',
                          errorText: uangKurang
                              ? 'Kurang dari total belanja'
                              : null,
                        ),
                        onChanged: (v) => vm.aturUang(bacaAngka(v)),
                      ),
                    ),
                    const SizedBox(height: 12),
                    GridView.count(
                      crossAxisCount: 2,
                      shrinkWrap: true,
                      physics: const NeverScrollableScrollPhysics(),
                      mainAxisSpacing: 8,
                      crossAxisSpacing: 8,
                      childAspectRatio: 3.4,
                      children: [
                        for (final (i, nilai) in vm.tombolCepat.indexed)
                          _TombolCepat(
                            label: i == 0 ? 'Uang pas' : formatRupiah(nilai),
                            dipilih: vm.uangDiterima == nilai,
                            onPressed: () => _pilihCepat(vm, nilai),
                          ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 16,
                        vertical: 14,
                      ),
                      decoration: BoxDecoration(
                        color: AppColors.surface,
                        border: Border.all(color: AppColors.border),
                        borderRadius: BorderRadius.circular(12),
                      ),
                      child: Row(
                        children: [
                          Expanded(
                            child: Text(
                              uangKurang ? 'Kurang' : 'Kembalian',
                              style: teks.bodyLarge,
                            ),
                          ),
                          Text(
                            vm.uangDiterima == 0
                                ? '–'
                                : formatRupiah(vm.kembalian.abs()),
                            style: teks.displaySmall!.copyWith(
                              fontSize: 24,
                              color: uangKurang
                                  ? AppColors.danger
                                  : AppColors.text,
                            ),
                          ),
                        ],
                      ),
                    ),
                    if (vm.galat != null) ...[
                      const SizedBox(height: 16),
                      BannerGalat(vm.galat!),
                      if (vm.kekurangan.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        OutlinedButton(
                          onPressed: () => Navigator.of(context).pop(),
                          child: const Text('Ubah keranjang'),
                        ),
                      ],
                    ],
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
                child: FilledButton(
                  onPressed: vm.bisaSelesaikan ? () => _selesaikan(vm) : null,
                  child: vm.sedangMengirim
                      ? const SizedBox.square(
                          dimension: 22,
                          child: CircularProgressIndicator(
                            strokeWidth: 2.5,
                            color: AppColors.disabled,
                          ),
                        )
                      : Text(vm.hasilTidakPasti ? 'Coba lagi' : 'Selesaikan'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _TombolCepat extends StatelessWidget {
  const _TombolCepat({
    required this.label,
    required this.dipilih,
    required this.onPressed,
  });

  final String label;
  final bool dipilih;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => OutlinedButton(
    onPressed: onPressed,
    style: OutlinedButton.styleFrom(
      backgroundColor: dipilih ? AppColors.primarySoft : AppColors.surface,
      foregroundColor: dipilih ? AppColors.onPrimarySoft : AppColors.text,
      side: BorderSide(
        color: dipilih ? AppColors.primary : AppColors.border,
        width: dipilih ? 2 : 1,
      ),
    ),
    child: Text(label),
  );
}

/// "100000" -> "100.000" saat diketik.
class _FormatRibuan extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(
    TextEditingValue lama,
    TextEditingValue baru,
  ) {
    if (baru.text.isEmpty) return baru;
    final teks = formatAngka(bacaAngka(baru.text));
    return TextEditingValue(
      text: teks,
      selection: TextSelection.collapsed(offset: teks.length),
    );
  }
}
