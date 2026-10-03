import 'package:flutter/material.dart';

import '../../modules/auth/pages/auth_page.dart';
import '../../modules/welcome/pages/welcome_page.dart';
import '../../shared/layouts/primary_shell.dart';

abstract final class AppRoutes {
  static const welcome = '/';
  static const dashboard = '/home';
  static const pantry = '/pantry';
  static const constraints = '/constraints';
  static const recommendations = '/recommendations';
  static const login = '/login';
  static const signup = '/signup';
  static const settings = '/settings';
  static const primary = [dashboard, pantry, constraints, recommendations];

  static Route<void> onGenerateRoute(
    RouteSettings settings, {
    bool authenticated = false,
  }) {
    const publicRoutes = {welcome, login, signup};
    final route = authenticated
        ? (publicRoutes.contains(settings.name) ? dashboard : settings.name)
        : (publicRoutes.contains(settings.name) ? settings.name : welcome);
    final page = switch (route) {
      welcome => const WelcomePage(),
      login => const AuthPage(),
      signup => const AuthPage(register: true),
      dashboard ||
      pantry ||
      constraints ||
      recommendations ||
      AppRoutes.settings => PrimaryShell(initialRoute: route!),
      _ =>
        authenticated
            ? const PrimaryShell(initialRoute: dashboard)
            : const WelcomePage(),
    };

    return PageRouteBuilder<void>(
      settings: settings,
      pageBuilder: (context, animation, secondaryAnimation) => page,
      transitionDuration: const Duration(milliseconds: 200),
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        if (MediaQuery.disableAnimationsOf(context)) return child;
        return FadeTransition(
          opacity: animation.drive(
            CurveTween(
              curve: const Interval(0.15, 1, curve: Curves.easeOutCubic),
            ),
          ),
          child: FadeTransition(
            opacity: ReverseAnimation(
              secondaryAnimation.drive(
                CurveTween(
                  curve: const Interval(0, 0.4, curve: Curves.easeOutCubic),
                ),
              ),
            ),
            child: child,
          ),
        );
      },
    );
  }
}
