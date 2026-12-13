import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/format.dart';
import '../../../data/models/produk.dart';
import '../../../data/repositories/produk_repository.dart';
import '../../../data/repositories/transaksi_repository.dart';
import '../../widgets/chip_status.dart';
import '../../widgets/gambar_produk.dart';
import '../../widgets/keadaan_layar.dart';
import '../../widgets/kolom_cari.dart';
import '../viewmodel/katalog_viewmodel.dart';
import '../viewmodel/keranjang_viewmodel.dart';
import 'keranjang_sheet.dart';

/// Layar Kasir (wireframe M02): katalog, pencarian, filter kategori, dan
/// bilah ringkasan keranjang (US-06, US-07).
class KasirView extends StatelessWidget {
  const KasirView({super.key});

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => KatalogViewModel(
      context.read<ProdukRepository>(),
      context.read<TransaksiRepository>(),
      context.read<KeranjangViewModel>(),
    )..muat(),
    child: const _Isi(),
  );
}

class _Isi extends StatefulWidget {
  const _Isi();

  @override
  State<_Isi> createState() => _IsiState();
}

class _IsiState extends State<_Isi> {
  String? _galatTerakhir;

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<KatalogViewModel>();
    final keranjang = context.watch<KeranjangViewModel>();

    // Pemuatan ulang gagal tetapi katalog lama masih tampil: snackbar.
    if (vm.galat != null && vm.sudahDimuat && vm.galat != _galatTerakhir) {
      WidgetsBinding.instance.addPostFrameCallback(
        (_) => tampilkanGalatMuat(context, vm.galat!, vm.muat),
      );
    }
    _galatTerakhir = vm.galat;

    return Scaffold(
      appBar: AppBar(title: const Text('Kasir')),
      body: Stack(
        children: [
          Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                child: KolomCari(onChanged: vm.cari),
              ),
              if (vm.sudahDimuat) _FilterKategori(vm),
              Expanded(
                child: !vm.sudahDimuat
                    ? KeadaanLayar(galat: vm.galat, onCobaLagi: vm.muat)
                    : RefreshIndicator(
                        onRefresh: vm.muat,
                        child: vm.produk.isEmpty
                            ? DaftarKosong(
                                vm.kataCari.isEmpty
                                    ? 'Belum ada produk yang dijual.'
                                    : 'Tidak ada produk bernama "${vm.kataCari.trim()}".',
                              )
                            : _Grid(
                                produk: vm.produk,
                                ruangBawah: keranjang.kosong ? 16 : 96,
                              ),
                      ),
              ),
            ],
          ),
          if (!keranjang.kosong)
            const Positioned(
              left: 12,
              right: 12,
              bottom: 12,
              child: _BilahKeranjang(),
            ),
        ],
      ),
    );
  }
}

class _FilterKategori extends StatelessWidget {
  const _FilterKategori(this.vm);

  final KatalogViewModel vm;

  @override
  Widget build(BuildContext context) {
    Widget chip(String label, int? id) {
      final aktif = vm.kategoriId == id;
      return Padding(
        padding: const EdgeInsets.only(right: 8),
        child: ChoiceChip(
          label: Text(label),
          selected: aktif,
          showCheckmark: false,
          onSelected: (_) => vm.pilihKategori(id),
          selectedColor: AppColors.primary,
          backgroundColor: AppColors.surface,
          labelStyle: Theme.of(context).textTheme.labelLarge!.copyWith(
            fontSize: 14,
            color: aktif ? Colors.white : AppColors.text,
          ),
          side: BorderSide(color: aktif ? AppColors.primary : AppColors.border),
          shape: const StadiumBorder(),
        ),
      );
    }

    return SizedBox(
      height: 56,
      child: ListView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.fromLTRB(16, 10, 8, 6),
        children: [
          chip('Semua', null),
          for (final k in vm.kategori) chip(k.nama, k.id),
        ],
      ),
    );
  }
}

class _Grid extends StatelessWidget {
  const _Grid({required this.produk, required this.ruangBawah});

  final List<Produk> produk;
  final double ruangBawah;

  @override
  Widget build(BuildContext context) => GridView.builder(
    physics: const AlwaysScrollableScrollPhysics(),
    padding: EdgeInsets.fromLTRB(16, 6, 16, ruangBawah),
    gridDelegate: const SliverGridDelegateWithMaxCrossAxisExtent(
      maxCrossAxisExtent: 220,
      mainAxisExtent: 196,
      crossAxisSpacing: 10,
      mainAxisSpacing: 10,
    ),
    itemCount: produk.length,
    itemBuilder: (_, i) => KartuProduk(produk[i]),
  );
}

/// Kartu produk katalog (panduan gaya): biasa, di keranjang (garis primary dan
/// lencana jumlah), habis (pudar, tidak bisa diketuk), tanpa foto.
class KartuProduk extends StatelessWidget {
  const KartuProduk(this.produk, {super.key});

  final Produk produk;

  void _tambah(BuildContext context) {
    final berhasil = context.read<KeranjangViewModel>().tambah(produk);
    if (!berhasil) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(
          SnackBar(content: Text('Stok ${produk.nama} tinggal ${produk.stok}')),
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    final jumlah = context.select<KeranjangViewModel, int>(
      (k) => k.jumlahDi(produk.id),
    );
    final teks = Theme.of(context).textTheme;
    final habis = produk.habis;
    final warnaTeks = habis ? AppColors.disabled : AppColors.text;

    return Semantics(
      button: !habis,
      enabled: !habis,
      label: habis ? '${produk.nama}, habis' : null,
      child: Card(
        clipBehavior: Clip.antiAlias,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: BorderSide(
            color: jumlah > 0 ? AppColors.primary : AppColors.border,
            width: jumlah > 0 ? 2 : 1,
          ),
        ),
        child: InkWell(
          onTap: habis ? null : () => _tambah(context),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              SizedBox(
                height: 92,
                child: Stack(
                  fit: StackFit.expand,
                  children: [
                    GambarProduk(url: produk.fotoUrl, redup: habis),
                    if (habis)
                      const Positioned(
                        left: 8,
                        top: 8,
                        child: ChipStatus.habis(),
                      ),
                    if (jumlah > 0)
                      Positioned(
                        right: 8,
                        top: 8,
                        child: CircleAvatar(
                          radius: 12,
                          backgroundColor: AppColors.primary,
                          child: Text(
                            '$jumlah',
                            style: teks.labelSmall!.copyWith(
                              color: Colors.white,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        produk.nama,
                        maxLines: 2,
                        overflow: TextOverflow.ellipsis,
                        style: teks.bodyMedium!.copyWith(
                          fontWeight: FontWeight.w600,
                          color: warnaTeks,
                        ),
                      ),
                      const Spacer(),
                      Text(
                        formatRupiah(produk.harga),
                        style: teks.titleMedium!.copyWith(
                          color: habis ? AppColors.disabled : AppColors.primary,
                        ),
                      ),
                      Text(
                        'Stok ${produk.stok}',
                        style: teks.bodySmall!.copyWith(
                          color: habis ? AppColors.disabled : AppColors.muted,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Bilah ringkasan keranjang di atas katalog; diketuk membuka lembar keranjang.
class _BilahKeranjang extends StatelessWidget {
  const _BilahKeranjang();

  @override
  Widget build(BuildContext context) {
    final k = context.watch<KeranjangViewModel>();
    final teks = Theme.of(context).textTheme;
    return Material(
      color: AppColors.dark,
      borderRadius: BorderRadius.circular(12),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => bukaKeranjang(context),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 10, 10, 10),
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(
                      '${k.jumlahUnit} item',
                      style: teks.bodySmall!.copyWith(
                        color: const Color(0xFFD6CBC2),
                      ),
                    ),
                    Text(
                      formatRupiah(k.total),
                      style: teks.titleMedium!.copyWith(
                        color: Colors.white,
                        fontSize: 18,
                      ),
                    ),
                  ],
                ),
              ),
              if (k.adaMasalah)
                const Padding(
                  padding: EdgeInsets.only(right: 8),
                  child: Icon(
                    Icons.error_outline,
                    color: Color(0xFFFCA5A5),
                    semanticLabel: 'Periksa stok',
                  ),
                ),
              FilledButton(
                onPressed: () => bukaKeranjang(context),
                style: FilledButton.styleFrom(minimumSize: const Size(0, 44)),
                child: const Text('Lihat keranjang'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
