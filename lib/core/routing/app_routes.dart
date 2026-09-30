import 'package:flutter/material.dart';

import '../../modules/constraints/pages/constraints_page.dart';
import '../../modules/auth/pages/auth_page.dart';
import '../../modules/settings/pages/settings_page.dart';
import '../../modules/dashboard/pages/dashboard_page.dart';
import '../../modules/pantry/pages/pantry_page.dart';
import '../../modules/recommendations/pages/recommendations_page.dart';
import '../../modules/welcome/pages/welcome_page.dart';

abstract final class AppRoutes {
  static const welcome = '/';
  static const dashboard = '/home';
  static const pantry = '/pantry';
  static const constraints = '/constraints';
  static const recommendations = '/recommendations';
  static const login = '/login';
  static const signup = '/signup';
  static const settings = '/settings';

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
      dashboard => const DashboardPage(),
      pantry => const PantryPage(),
      constraints => const ConstraintsPage(),
      recommendations => const RecommendationsPage(),
      AppRoutes.settings => const SettingsPage(),
      _ => authenticated ? const DashboardPage() : const WelcomePage(),
    };

    return PageRouteBuilder<void>(
      settings: settings,
      pageBuilder: (context, animation, secondaryAnimation) => page,
      transitionDuration: const Duration(milliseconds: 200),
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        return FadeTransition(
          opacity: CurvedAnimation(parent: animation, curve: Curves.easeInOut),
          child: child,
        );
      },
    );
  }
}
