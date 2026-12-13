import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/theme/app_colors.dart';
import '../../../core/utils/validasi.dart';
import '../../../data/repositories/auth_repository.dart';
import '../../widgets/banner_galat.dart';
import '../../widgets/isian_berlabel.dart';
import '../viewmodel/login_viewmodel.dart';

/// Layar Login (wireframe M01). Tidak ada pendaftaran mandiri (US-01 KP 5).
class LoginView extends StatelessWidget {
  const LoginView({super.key});

  @override
  Widget build(BuildContext context) => ChangeNotifierProvider(
    create: (context) => LoginViewModel(context.read<AuthRepository>()),
    child: const _LoginForm(),
  );
}

class _LoginForm extends StatefulWidget {
  const _LoginForm();

  @override
  State<_LoginForm> createState() => _LoginFormState();
}

class _LoginFormState extends State<_LoginForm> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _sembunyikan = true;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _masuk() async {
    FocusScope.of(context).unfocus();
    if (!_formKey.currentState!.validate()) return;
    await context.read<LoginViewModel>().masuk(_email.text, _password.text);
  }

  @override
  Widget build(BuildContext context) {
    final vm = context.watch<LoginViewModel>();
    final teks = Theme.of(context).textTheme;

    return Scaffold(
      body: SafeArea(
        child: LayoutBuilder(
          builder: (context, ukuran) => SingleChildScrollView(
            padding: const EdgeInsets.symmetric(horizontal: 24),
            child: ConstrainedBox(
              constraints: BoxConstraints(minHeight: ukuran.maxHeight),
              child: Form(
                key: _formKey,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const SizedBox(height: 72),
                      const _Logo(),
                      const SizedBox(height: 20),
                      Text(
                        'Toko Roti Senja',
                        textAlign: TextAlign.center,
                        style: teks.titleLarge!.copyWith(
                          fontSize: 24,
                          fontWeight: FontWeight.w700,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Masuk untuk mulai berjualan',
                        textAlign: TextAlign.center,
                        style: teks.bodyMedium!.copyWith(
                          color: AppColors.muted,
                        ),
                      ),
                      const SizedBox(height: 40),
                      IsianBerlabel(
                        label: 'Email',
                        child: TextFormField(
                          controller: _email,
                          keyboardType: TextInputType.emailAddress,
                          textInputAction: TextInputAction.next,
                          autofillHints: const [AutofillHints.email],
                          autocorrect: false,
                          enabled: !vm.sedangMemuat,
                          validator: validasiEmail,
                          onChanged: (_) => vm.hapusGalat(),
                          decoration: const InputDecoration(
                            hintText: 'nama@tokorotisenja.id',
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      IsianBerlabel(
                        label: 'Password',
                        child: TextFormField(
                          controller: _password,
                          obscureText: _sembunyikan,
                          enableSuggestions: false,
                          autocorrect: false,
                          textInputAction: TextInputAction.done,
                          autofillHints: const [AutofillHints.password],
                          enabled: !vm.sedangMemuat,
                          validator: validasiPasswordMasuk,
                          onChanged: (_) => vm.hapusGalat(),
                          onFieldSubmitted: (_) => _masuk(),
                          decoration: InputDecoration(
                            suffixIcon: ExcludeFocusTraversal(
                              child: IconButton(
                                tooltip: _sembunyikan
                                    ? 'Tampilkan password'
                                    : 'Sembunyikan password',
                                icon: Icon(
                                  _sembunyikan
                                      ? Icons.visibility_outlined
                                      : Icons.visibility_off_outlined,
                                ),
                                onPressed: () => setState(
                                  () => _sembunyikan = !_sembunyikan,
                                ),
                              ),
                            ),
                          ),
                        ),
                      ),
                      if (vm.galat case final galat?) ...[
                        const SizedBox(height: 16),
                        BannerGalat(galat),
                      ],
                      const SizedBox(height: 24),
                      FilledButton(
                        onPressed: vm.sedangMemuat ? null : _masuk,
                        child: vm.sedangMemuat
                            ? const SizedBox.square(
                                dimension: 20,
                                child: CircularProgressIndicator(
                                  strokeWidth: 2,
                                  semanticsLabel: 'Sedang masuk',
                                ),
                              )
                            : const Text('Masuk'),
                      ),
                      const SizedBox(height: 48),
                      Padding(
                        padding: const EdgeInsets.only(bottom: 24),
                        child: Text(
                          'Akun dibuat oleh admin toko.\n'
                          'Hubungi admin bila lupa password.',
                          textAlign: TextAlign.center,
                          style: teks.bodySmall!.copyWith(
                            color: AppColors.muted,
                          ),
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

class _Logo extends StatelessWidget {
  const _Logo();

  @override
  Widget build(BuildContext context) => const Center(
    child: CircleAvatar(
      radius: 36,
      backgroundColor: AppColors.primarySoft,
      child: Icon(
        Icons.bakery_dining_outlined,
        size: 36,
        color: AppColors.primary,
      ),
    ),
  );
}
