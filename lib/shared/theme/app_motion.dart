import 'package:flutter/material.dart';

/// One reduced-motion policy for the app's existing, brief UI transitions.
abstract final class AppMotion {
  static bool reduced(BuildContext context) =>
      MediaQuery.maybeOf(context)?.disableAnimations ??
      WidgetsBinding
          .instance
          .platformDispatcher
          .accessibilityFeatures
          .disableAnimations;

  static Duration duration(BuildContext context, int milliseconds) =>
      reduced(context) ? Duration.zero : Duration(milliseconds: milliseconds);
}
