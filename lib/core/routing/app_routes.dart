import 'package:flutter/material.dart';

import '../../modules/constraints/pages/constraints_page.dart';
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

  static Route<void> onGenerateRoute(RouteSettings settings) {
    final page = switch (settings.name) {
      welcome => const WelcomePage(),
      dashboard => const DashboardPage(),
      pantry => const PantryPage(),
      constraints => const ConstraintsPage(),
      recommendations => const RecommendationsPage(),
      _ => const DashboardPage(),
    };

    return PageRouteBuilder<void>(
      settings: settings,
      pageBuilder: (context, animation, secondaryAnimation) => page,
      transitionDuration: const Duration(milliseconds: 200),
      transitionsBuilder: (context, animation, secondaryAnimation, child) {
        return FadeTransition(
          opacity: CurvedAnimation(
            parent: animation,
            curve: Curves.easeInOut,
          ),
          child: child,
        );
      },
    );
  }
}
