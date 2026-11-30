import 'package:flutter/material.dart';

import '../models/pengguna.dart';
import '../state/pengaturan.dart';
import '../state/sesi.dart';
import '../utils/format.dart';
import '../widgets/dialog_api_url.dart';

class PengaturanPage extends StatelessWidget {
  const PengaturanPage({super.key, required this.settings});
  final PengaturanState settings;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Pengaturan')),
    // Dibangun ulang saat pengaturan atau pengguna yang login berubah.
    body: ListenableBuilder(
      listenable: Listenable.merge([settings, pengguna]),
      builder: (context, _) => ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (pengguna.value case final p?) ...[
            _KartuAkun(pengguna: p),
            const SizedBox(height: 12),
          ],
          SwitchListTile(
            title: const Text('Mode gelap'),
            value: settings.gelap,
            onChanged: settings.setGelap,
          ),
          ListTile(
            title: const Text('Target tabungan harian'),
            subtitle: Text(rupiah(settings.target)),
            trailing: SizedBox(
              width: 160,
              child: Slider(
                min: 5000,
                max: 100000,
                divisions: 19,
                value: settings.target.toDouble(),
                onChanged: (value) => settings.setTarget(value.round()),
              ),
            ),
          ),
          const Divider(),
          const ListTile(title: Text('Warna tema')),
          Wrap(
            spacing: 12,
            children: [Colors.teal, Colors.indigo, Colors.orange, Colors.pink]
                .map(
                  (color) => InkWell(
                    onTap: () => settings.setWarna(color),
                    child: CircleAvatar(
                      backgroundColor: color,
                      child: settings.warna.toARGB32() == color.toARGB32()
                          ? const Icon(Icons.check, color: Colors.white)
                          : null,
                    ),
                  ),
                )
                .toList(),
          ),
          const Divider(),
          ListTile(
            leading: const Icon(Icons.link),
            title: const Text('Alamat API'),
            subtitle: Text(settings.apiUrl),
            trailing: const Icon(Icons.edit_outlined),
            onTap: () => ubahApiUrl(context, settings),
          ),
          ListTile(
            leading: const Icon(Icons.dns_outlined),
            title: const Text('Status server'),
            subtitle: const Text('Periksa koneksi ke TabungKu API'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.pushNamed(context, '/status'),
          ),
        ],
      ),
    ),
  );
}

/// Kartu akun: nama, email, dan tombol Keluar.
class _KartuAkun extends StatelessWidget {
  const _KartuAkun({required this.pengguna});
  final Pengguna pengguna;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(4, 8, 16, 12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.end,
          children: [
            ListTile(
              leading: CircleAvatar(
                backgroundColor: colors.primary,
                foregroundColor: colors.onPrimary,
                child: Text(pengguna.inisial),
              ),
              title: Text(
                pengguna.nama,
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
              subtitle: Text(pengguna.email),
            ),
            OutlinedButton.icon(
              onPressed: () => _keluar(context),
              icon: const Icon(Icons.logout),
              label: const Text('Keluar'),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _keluar(BuildContext context) async {
    final yakin = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Keluar dari akun?'),
        content: Text(
          'Token login di perangkat ini akan dihapus. Masuk lagi sebagai '
          '${pengguna.email} untuk melanjutkan.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Batal'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Keluar'),
          ),
        ],
      ),
    );
    // Rute '/' otomatis menampilkan Login setelah pengguna.value = null.
    if (yakin == true) await hapusSesi();
  }
}
