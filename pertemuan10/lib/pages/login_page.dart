import 'package:flutter/material.dart';

import '../services/api_exception.dart';
import '../services/auth_api.dart';
import '../state/pengaturan.dart';
import '../utils/validasi.dart';
import '../widgets/dialog_api_url.dart';
import '../widgets/field_password.dart';
import '../widgets/kotak_galat.dart';

class LoginPage extends StatefulWidget {
  const LoginPage({super.key, required this.settings, this.api});
  final PengaturanState settings;

  /// Dapat diganti di widget test (misalnya `AuthApi(client: MockClient(...))`).
  final AuthApi? api;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  late final _api = widget.api ?? AuthApi();
  bool _memuat = false;
  String? _galat;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _masuk() async {
    if (_memuat || !_formKey.currentState!.validate()) return;
    setState(() {
      _memuat = true;
      _galat = null;
    });
    try {
      await _api.masuk(_email.text, _password.text);
      // Berhasil: pengguna.value terisi sehingga rute '/' berganti sendiri
      // ke ShellPage dan halaman ini dibuang.
    } catch (e) {
      if (mounted) setState(() => _galat = pesanGalat(e));
    } finally {
      if (mounted) setState(() => _memuat = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 420),
              child: Form(
                key: _formKey,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Icon(
                        Icons.savings_outlined,
                        size: 72,
                        color: theme.colorScheme.primary,
                      ),
                      const SizedBox(height: 8),
                      Text(
                        'TabungKu',
                        textAlign: TextAlign.center,
                        style: theme.textTheme.headlineMedium?.copyWith(
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      Text(
                        'Masuk untuk melanjutkan',
                        textAlign: TextAlign.center,
                        style: theme.textTheme.bodyMedium,
                      ),
                      const SizedBox(height: 32),
                      TextFormField(
                        controller: _email,
                        keyboardType: TextInputType.emailAddress,
                        autocorrect: false,
                        textInputAction: TextInputAction.next,
                        autofillHints: const [AutofillHints.email],
                        decoration: const InputDecoration(
                          labelText: 'Email',
                          border: OutlineInputBorder(),
                          prefixIcon: Icon(Icons.email_outlined),
                        ),
                        validator: validasiEmail,
                      ),
                      const SizedBox(height: 16),
                      FieldPassword(
                        controller: _password,
                        validator: validasiPasswordMasuk,
                        textInputAction: TextInputAction.done,
                        autofillHints: const [AutofillHints.password],
                        onFieldSubmitted: (_) => _masuk(),
                      ),
                      if (_galat != null) ...[
                        const SizedBox(height: 16),
                        KotakGalat(pesan: _galat!),
                      ],
                      const SizedBox(height: 24),
                      FilledButton(
                        onPressed: _memuat ? null : _masuk,
                        style: FilledButton.styleFrom(
                          minimumSize: const Size.fromHeight(48),
                        ),
                        child: _memuat
                            ? const SizedBox.square(
                                dimension: 22,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2.5,
                                ),
                              )
                            : const Text('Masuk'),
                      ),
                      const SizedBox(height: 12),
                      Row(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          const Text('Belum punya akun?'),
                          TextButton(
                            onPressed: _memuat
                                ? null
                                : () => Navigator.pushNamed(context, '/daftar'),
                            child: const Text('Daftar'),
                          ),
                        ],
                      ),
                      const Divider(height: 32),
                      TextButton.icon(
                        onPressed: () =>
                            Navigator.pushNamed(context, '/status'),
                        icon: const Icon(Icons.dns_outlined),
                        label: const Text('Status server'),
                      ),
                      ListenableBuilder(
                        listenable: widget.settings,
                        builder: (context, _) => TextButton.icon(
                          onPressed: () => ubahApiUrl(context, widget.settings),
                          icon: const Icon(Icons.link),
                          label: Text('Server: ${widget.settings.apiUrl}'),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
