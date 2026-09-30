import 'package:flutter/material.dart';

abstract final class AppPalette {
  static const parchment = Color(0xFFF3EDDF);
  static const paper = Color(0xFFF9F5EA);
  static const charcoal = Color(0xFF252820);
  static const olive = Color(0xFF414A2C);
  static const sage = Color(0xFF84906A);
  static const gold = Color(0xFFDDB34D);
  static const amber = Color(0xFFBD8525);
  static const line = Color(0xFFD9D2C0);
  static const muted = Color(0xFF6B6E60);
}

abstract final class AppTheme {
  static final light = ThemeData(
    useMaterial3: true,
    scaffoldBackgroundColor: AppPalette.parchment,
    colorScheme: const ColorScheme.light(
      primary: AppPalette.olive,
      onPrimary: AppPalette.paper,
      secondary: AppPalette.gold,
      onSecondary: AppPalette.charcoal,
      surface: AppPalette.paper,
      onSurface: AppPalette.charcoal,
      outline: AppPalette.line,
    ),
    textTheme: const TextTheme(
      displayLarge: TextStyle(
        fontSize: 45,
        height: 1.08,
        fontWeight: FontWeight.w800,
        letterSpacing: -1.8,
        color: AppPalette.charcoal,
      ),
      headlineLarge: TextStyle(
        fontSize: 31,
        height: 1.12,
        fontWeight: FontWeight.w800,
        letterSpacing: -0.8,
        color: AppPalette.charcoal,
      ),
      headlineMedium: TextStyle(
        fontSize: 24,
        height: 1.16,
        fontWeight: FontWeight.w800,
        letterSpacing: -0.5,
        color: AppPalette.charcoal,
      ),
      titleLarge: TextStyle(
        fontSize: 19,
        fontWeight: FontWeight.w700,
        color: AppPalette.charcoal,
      ),
      titleMedium: TextStyle(
        fontSize: 16,
        fontWeight: FontWeight.w700,
        color: AppPalette.charcoal,
      ),
      bodyLarge: TextStyle(
        fontSize: 16,
        height: 1.5,
        color: AppPalette.charcoal,
      ),
      bodyMedium: TextStyle(
        fontSize: 14,
        height: 1.45,
        color: AppPalette.muted,
      ),
      labelLarge: TextStyle(
        fontSize: 14,
        fontWeight: FontWeight.w800,
        letterSpacing: 0.2,
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: const Color(0xFFF1ECDF),
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: const BorderSide(color: AppPalette.line),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: const BorderSide(color: AppPalette.line),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(6),
        borderSide: const BorderSide(color: AppPalette.olive, width: 1.5),
      ),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: AppPalette.gold,
        foregroundColor: AppPalette.charcoal,
        minimumSize: const Size.fromHeight(54),
        padding: const EdgeInsets.symmetric(horizontal: 22),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
        textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: AppPalette.charcoal,
        minimumSize: const Size.fromHeight(50),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(6)),
        side: const BorderSide(color: AppPalette.line),
      ),
    ),
    dividerTheme: const DividerThemeData(color: AppPalette.line, thickness: 1),
    cardTheme: CardThemeData(
      color: AppPalette.paper,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(6),
        side: const BorderSide(color: AppPalette.line),
      ),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: AppPalette.paper,
      selectedColor: AppPalette.gold,
      side: const BorderSide(color: AppPalette.line),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(5)),
      labelStyle: const TextStyle(
        color: AppPalette.charcoal,
        fontWeight: FontWeight.w600,
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      height: 70,
      backgroundColor: Colors.transparent,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      indicatorColor: AppPalette.gold,
      indicatorShape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(5),
      ),
      labelTextStyle: WidgetStateProperty.all(
        const TextStyle(
          fontSize: 11,
          fontWeight: FontWeight.w700,
          color: AppPalette.charcoal,
        ),
      ),
    ),
  );
}
