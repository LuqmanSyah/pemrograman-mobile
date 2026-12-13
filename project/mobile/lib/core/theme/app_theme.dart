import 'package:flutter/material.dart';

import 'app_colors.dart';

/// ThemeData Material 3 sesuai Panduan Gaya Mobile: Roboto, spasi kelipatan 4,
/// sudut 8/12/20/penuh, tombol dan isian setinggi 48 dengan sudut 12.
abstract final class AppTheme {
  static const _sudut12 = BorderRadius.all(Radius.circular(12));

  static const textTheme = TextTheme(
    displaySmall: TextStyle(fontSize: 28, fontWeight: FontWeight.w700),
    titleLarge: TextStyle(fontSize: 20, fontWeight: FontWeight.w600),
    titleMedium: TextStyle(fontSize: 16, fontWeight: FontWeight.w600),
    labelLarge: TextStyle(fontSize: 15, fontWeight: FontWeight.w600),
    bodyLarge: TextStyle(fontSize: 15, fontWeight: FontWeight.w400),
    bodyMedium: TextStyle(fontSize: 14, fontWeight: FontWeight.w400),
    bodySmall: TextStyle(fontSize: 12, fontWeight: FontWeight.w400),
    labelSmall: TextStyle(fontSize: 11, fontWeight: FontWeight.w600),
  );

  static ThemeData get light {
    final scheme = ColorScheme.fromSeed(
      seedColor: AppColors.primary,
      primary: AppColors.primary,
      onPrimary: Colors.white,
      primaryContainer: AppColors.primarySoft,
      onPrimaryContainer: AppColors.onPrimarySoft,
      surface: AppColors.surface,
      onSurface: AppColors.text,
      onSurfaceVariant: AppColors.muted,
      outline: AppColors.border,
      outlineVariant: AppColors.border,
      error: AppColors.danger,
      errorContainer: AppColors.dangerSoft,
    );
    const tombol = Size.fromHeight(48);
    const bentukTombol = RoundedRectangleBorder(borderRadius: _sudut12);

    return ThemeData(
      useMaterial3: true,
      colorScheme: scheme,
      fontFamily: 'Roboto',
      scaffoldBackgroundColor: AppColors.background,
      textTheme: textTheme.apply(
        bodyColor: AppColors.text,
        displayColor: AppColors.text,
      ),
      appBarTheme: AppBarTheme(
        backgroundColor: AppColors.surface,
        foregroundColor: AppColors.text,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: false,
        titleTextStyle: textTheme.titleLarge!.copyWith(color: AppColors.text),
        shape: const Border(bottom: BorderSide(color: AppColors.border)),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          minimumSize: tombol,
          shape: bentukTombol,
          textStyle: textTheme.labelLarge,
          disabledBackgroundColor: AppColors.neutralSoft,
          disabledForegroundColor: AppColors.disabled,
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          minimumSize: tombol,
          shape: bentukTombol,
          textStyle: textTheme.labelLarge,
          foregroundColor: AppColors.text,
          side: const BorderSide(color: AppColors.border),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          minimumSize: const Size(48, 48),
          textStyle: textTheme.labelLarge,
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.surface,
        isDense: false,
        constraints: const BoxConstraints(minHeight: 48),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: 16,
          vertical: 14,
        ),
        hintStyle: textTheme.bodyLarge!.copyWith(color: AppColors.disabled),
        border: _garis(AppColors.border),
        enabledBorder: _garis(AppColors.border),
        focusedBorder: _garis(AppColors.primary, lebar: 2),
        errorBorder: _garis(AppColors.danger),
        focusedErrorBorder: _garis(AppColors.danger, lebar: 2),
        errorStyle: textTheme.bodySmall!.copyWith(color: AppColors.danger),
      ),
      cardTheme: const CardThemeData(
        color: AppColors.surface,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: _sudut12,
          side: BorderSide(color: AppColors.border),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: AppColors.border,
        thickness: 1,
        space: 1,
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: AppColors.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: AppColors.primarySoft,
        labelTextStyle: WidgetStateProperty.resolveWith(
          (s) => textTheme.labelSmall!.copyWith(
            color: s.contains(WidgetState.selected)
                ? AppColors.primary
                : AppColors.muted,
          ),
        ),
        iconTheme: WidgetStateProperty.resolveWith(
          (s) => IconThemeData(
            color: s.contains(WidgetState.selected)
                ? AppColors.primary
                : AppColors.muted,
          ),
        ),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppColors.dark,
        actionTextColor: const Color(0xFFFB923C),
        contentTextStyle: textTheme.bodyMedium!.copyWith(color: Colors.white),
        shape: const RoundedRectangleBorder(
          borderRadius: BorderRadius.all(Radius.circular(8)),
        ),
      ),
    );
  }

  static OutlineInputBorder _garis(Color warna, {double lebar = 1}) =>
      OutlineInputBorder(
        borderRadius: _sudut12,
        borderSide: BorderSide(color: warna, width: lebar),
      );
}
