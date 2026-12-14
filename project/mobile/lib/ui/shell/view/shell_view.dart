import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../data/models/pengguna.dart';
import '../../dashboard/view/dashboard_view.dart';
import '../../kasir/view/kasir_view.dart';
import '../../kasir/viewmodel/keranjang_viewmodel.dart';
import '../../prediksi/view/prediksi_view.dart';
import '../../profil/view/profil_view.dart';
import '../../riwayat/view/riwayat_view.dart';
import '../../stok/view/stok_view.dart';

/// Satu tab navigasi bawah.
class _Tab {
  const _Tab(this.label, this.ikon, this.ikonAktif, this.halaman);

  final String label;
  final IconData ikon;
  final IconData ikonAktif;
  final Widget halaman;
}

/// Navigasi bawah sesuai peran (PRD 9.1):
/// - kasir: Kasir, Riwayat, Stok, Profil (layar awal Kasir);
/// - pemilik: Dashboard, Kasir, Prediksi, Stok, Profil (layar awal Dashboard).
class ShellView extends StatefulWidget {
  const ShellView({super.key, required this.peran});

  final Peran peran;

  @override
  State<ShellView> createState() => _ShellViewState();
}

class _ShellViewState extends State<ShellView> {
  int _indeks = 0;
  // P01 cukup satu query. Buat tab lain saat pertama dibuka, lalu
  // pertahankan state-nya di IndexedStack selama sesi yang sama.
  final _dibuka = <int>{0};

  void _pilihTab(int i) => setState(() {
    _indeks = i;
    _dibuka.add(i);
  });

  static const _kasir = _Tab(
    'Kasir',
    Icons.grid_view_outlined,
    Icons.grid_view_rounded,
    KasirView(),
  );
  static const _riwayat = _Tab(
    'Riwayat',
    Icons.history_outlined,
    Icons.history,
    RiwayatView(pemilik: false),
  );
  static const _stok = _Tab(
    'Stok',
    Icons.inventory_2_outlined,
    Icons.inventory_2,
    StokView(),
  );
  static const _stokPemilik = _Tab(
    'Stok',
    Icons.inventory_2_outlined,
    Icons.inventory_2,
    StokView(pemilik: true),
  );
  static const _prediksi = _Tab(
    'Prediksi',
    Icons.insights_outlined,
    Icons.insights,
    // Navigator sendiri: detail produk (P03) dibuka di dalam tab.
    _NavigatorTab(PrediksiView()),
  );

  /// Dashboard memindahkan tab lewat "Lihat stok" dan "Lihat semua", jadi
  /// dibuat sekali dengan callback ke state ini.
  late final _dashboard = _Tab(
    'Dashboard',
    Icons.space_dashboard_outlined,
    Icons.space_dashboard,
    // Navigator sendiri: Riwayat dibuka dari Dashboard dengan navigasi
    // bawah tetap terlihat (wireframe P05).
    _NavigatorTab(
      DashboardView(
        onLihatStok: () => _pilihTab(3),
        onLihatPrediksi: () => _pilihTab(2),
      ),
    ),
  );
  static const _profil = _Tab(
    'Profil',
    Icons.person_outline,
    Icons.person,
    ProfilView(),
  );

  List<_Tab> get _tab => switch (widget.peran) {
    Peran.kasir => const [_kasir, _riwayat, _stok, _profil],
    Peran.pemilik => [_dashboard, _kasir, _prediksi, _stokPemilik, _profil],
  };

  @override
  void didUpdateWidget(ShellView lama) {
    super.didUpdateWidget(lama);
    // Peran diubah admin (terbaca saat profil disegarkan): kembali ke awal.
    if (lama.peran != widget.peran) {
      _indeks = 0;
      _dibuka
        ..clear()
        ..add(0);
    }
  }

  @override
  Widget build(BuildContext context) {
    final tab = _tab;
    // Keranjang hidup selama sesi login (DESAIN-TEKNIS 8.3): di atas
    // IndexedStack, sehingga tidak hilang saat berpindah tab (US-07 KP 6).
    // Shell dibuat ulang per akun (ValueKey), jadi keranjang ikut kosong.
    return ChangeNotifierProvider(
      create: (_) => KeranjangViewModel(),
      child: Scaffold(
        // IndexedStack: isi tab (misalnya keranjang di M4) tetap ada saat
        // berpindah tab (US-07 KP 6).
        body: IndexedStack(
          index: _indeks,
          children: [
            for (final (i, t) in tab.indexed)
              _dibuka.contains(i) ? t.halaman : const SizedBox.shrink(),
          ],
        ),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _indeks,
          onDestinationSelected: _pilihTab,
          destinations: [
            for (final t in tab)
              NavigationDestination(
                icon: Icon(t.ikon),
                selectedIcon: Icon(t.ikonAktif),
                label: t.label,
              ),
          ],
        ),
      ),
    );
  }
}

/// Tab dengan tumpukan halamannya sendiri. Tombol Kembali Android menutup
/// halaman di tab ini lebih dulu sebelum keluar dari aplikasi.
class _NavigatorTab extends StatefulWidget {
  const _NavigatorTab(this.akar);

  final Widget akar;

  @override
  State<_NavigatorTab> createState() => _NavigatorTabState();
}

class _NavigatorTabState extends State<_NavigatorTab> {
  final _kunci = GlobalKey<NavigatorState>();

  @override
  Widget build(BuildContext context) => NavigatorPopHandler<Object?>(
    onPopWithResult: (_) => _kunci.currentState?.maybePop(),
    child: Navigator(
      key: _kunci,
      onGenerateRoute: (_) =>
          MaterialPageRoute<void>(builder: (_) => widget.akar),
    ),
  );
}
