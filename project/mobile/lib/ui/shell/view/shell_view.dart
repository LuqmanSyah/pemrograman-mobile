import 'package:flutter/material.dart';

import '../../../data/models/pengguna.dart';
import '../../profil/view/profil_view.dart';
import '../../widgets/halaman_segera.dart';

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

  static const _kasir = _Tab(
    'Kasir',
    Icons.grid_view_outlined,
    Icons.grid_view_rounded,
    HalamanSegera(judul: 'Kasir', tahap: 'M4'),
  );
  static const _riwayat = _Tab(
    'Riwayat',
    Icons.history_outlined,
    Icons.history,
    HalamanSegera(judul: 'Riwayat transaksi', tahap: 'M4'),
  );
  static const _stok = _Tab(
    'Stok',
    Icons.inventory_2_outlined,
    Icons.inventory_2,
    HalamanSegera(judul: 'Stok', tahap: 'M4'),
  );
  static const _dashboard = _Tab(
    'Dashboard',
    Icons.space_dashboard_outlined,
    Icons.space_dashboard,
    HalamanSegera(judul: 'Dashboard', tahap: 'M5'),
  );
  static const _prediksi = _Tab(
    'Prediksi',
    Icons.insights_outlined,
    Icons.insights,
    HalamanSegera(judul: 'Prediksi', tahap: 'M5'),
  );
  static const _profil = _Tab(
    'Profil',
    Icons.person_outline,
    Icons.person,
    ProfilView(),
  );

  List<_Tab> get _tab => switch (widget.peran) {
    Peran.kasir => const [_kasir, _riwayat, _stok, _profil],
    Peran.pemilik => const [_dashboard, _kasir, _prediksi, _stok, _profil],
  };

  @override
  void didUpdateWidget(ShellView lama) {
    super.didUpdateWidget(lama);
    // Peran diubah admin (terbaca saat profil disegarkan): kembali ke awal.
    if (lama.peran != widget.peran) _indeks = 0;
  }

  @override
  Widget build(BuildContext context) {
    final tab = _tab;
    return Scaffold(
      // IndexedStack: isi tab (misalnya keranjang di M4) tetap ada saat
      // berpindah tab (US-07 KP 6).
      body: IndexedStack(
        index: _indeks,
        children: [for (final t in tab) t.halaman],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _indeks,
        onDestinationSelected: (i) => setState(() => _indeks = i),
        destinations: [
          for (final t in tab)
            NavigationDestination(
              icon: Icon(t.ikon),
              selectedIcon: Icon(t.ikonAktif),
              label: t.label,
            ),
        ],
      ),
    );
  }
}
