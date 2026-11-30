import 'package:flutter/material.dart';

import '../services/api_exception.dart';
import '../services/auth_api.dart';
import '../utils/validasi.dart';
import '../widgets/field_password.dart';
import '../widgets/kotak_galat.dart';

class RegisterPage extends StatefulWidget {
  const RegisterPage({super.key, this.api});

  /// Dapat diganti di widget test.
  final AuthApi? api;

  @override
  State<RegisterPage> createState() => _RegisterPageState();
}

class _RegisterPageState extends State<RegisterPage> {
  final _formKey = GlobalKey<FormState>();
  final _nama = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _ulangi = TextEditingController();
  late final _api = widget.api ?? AuthApi();
  bool _memuat = false;
  String? _galat;

  /// Email yang sudah berhasil didaftarkan. Bila login setelahnya gagal
  /// (misalnya jaringan putus), menekan Daftar lagi cukup mengulang login,
  /// bukan mendaftar ulang yang akan ditolak 409.
  String? _terdaftar;

  @override
  void dispose() {
    for (final c in [_nama, _email, _password, _ulangi]) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _daftar() async {
    if (_memuat || !_formKey.currentState!.validate()) return;
    setState(() {
      _memuat = true;
      _galat = null;
    });
    final email = _email.text.trim();
    try {
      if (_terdaftar != email) {
        await _api.daftar(_nama.text, email, _password.text);
        _terdaftar = email;
      }
      // Setelah berhasil langsung login.
      await _api.masuk(email, _password.text);
      if (!mounted) return;
      // Rute '/' di bawah halaman ini sudah berganti ke ShellPage (Hari Ini).
      Navigator.popUntil(context, (route) => route.isFirst);
    } catch (e) {
      if (mounted) setState(() => _galat = pesanGalat(e));
    } finally {
      if (mounted) setState(() => _memuat = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Daftar akun')),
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
                    TextFormField(
                      controller: _nama,
                      textCapitalization: TextCapitalization.words,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.name],
                      decoration: const InputDecoration(
                        labelText: 'Nama',
                        border: OutlineInputBorder(),
                        prefixIcon: Icon(Icons.person_outline),
                      ),
                      validator: validasiNama,
                    ),
                    const SizedBox(height: 16),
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
                      helperText:
                          'Minimal $passwordMin karakter, '
                          'berisi huruf dan angka',
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.newPassword],
                      validator: validasiPasswordBaru,
                    ),
                    const SizedBox(height: 16),
                    FieldPassword(
                      controller: _ulangi,
                      label: 'Ulangi password',
                      textInputAction: TextInputAction.done,
                      onFieldSubmitted: (_) => _daftar(),
                      validator: (nilai) => nilai != _password.text
                          ? 'Password tidak sama'
                          : null,
                    ),
                    if (_galat != null) ...[
                      const SizedBox(height: 16),
                      KotakGalat(pesan: _galat!),
                    ],
                    const SizedBox(height: 24),
                    FilledButton(
                      onPressed: _memuat ? null : _daftar,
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
                          : const Text('Daftar'),
                    ),
                    const SizedBox(height: 12),
                    TextButton(
                      onPressed: _memuat ? null : () => Navigator.pop(context),
                      child: const Text('Sudah punya akun? Masuk'),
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
