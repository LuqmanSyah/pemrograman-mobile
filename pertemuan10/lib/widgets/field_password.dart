import 'package:flutter/material.dart';

/// Field password dengan tombol tampilkan/sembunyikan.
class FieldPassword extends StatefulWidget {
  const FieldPassword({
    super.key,
    required this.controller,
    this.label = 'Password',
    this.validator,
    this.helperText,
    this.textInputAction,
    this.onFieldSubmitted,
    this.autofillHints,
  });

  final TextEditingController controller;
  final String label;
  final FormFieldValidator<String>? validator;
  final String? helperText;
  final TextInputAction? textInputAction;
  final ValueChanged<String>? onFieldSubmitted;
  final Iterable<String>? autofillHints;

  @override
  State<FieldPassword> createState() => _FieldPasswordState();
}

class _FieldPasswordState extends State<FieldPassword> {
  bool _sembunyi = true;

  @override
  Widget build(BuildContext context) => TextFormField(
    controller: widget.controller,
    obscureText: _sembunyi,
    enableSuggestions: false,
    autocorrect: false,
    autofillHints: widget.autofillHints,
    textInputAction: widget.textInputAction,
    onFieldSubmitted: widget.onFieldSubmitted,
    validator: widget.validator,
    decoration: InputDecoration(
      labelText: widget.label,
      helperText: widget.helperText,
      helperMaxLines: 2,
      errorMaxLines: 2,
      border: const OutlineInputBorder(),
      prefixIcon: const Icon(Icons.lock_outline),
      // ExcludeFocusTraversal: tombol "Next" di keyboard melompat ke field
      // berikutnya, bukan ke tombol mata ini (tetap bisa diketuk).
      suffixIcon: ExcludeFocusTraversal(
        child: IconButton(
          tooltip: _sembunyi ? 'Tampilkan password' : 'Sembunyikan password',
          icon: Icon(_sembunyi ? Icons.visibility : Icons.visibility_off),
          onPressed: () => setState(() => _sembunyi = !_sembunyi),
        ),
      ),
    ),
  );
}
