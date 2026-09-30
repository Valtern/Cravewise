import 'package:flutter/material.dart';

import '../../core/routing/app_routes.dart';
import '../theme/app_theme.dart';
import '../widgets/grain_background.dart';

class AppScaffold extends StatelessWidget {
  const AppScaffold({
    super.key,
    required this.currentRoute,
    required this.eyebrow,
    required this.title,
    required this.subtitle,
    required this.children,
  });

  final String currentRoute;
  final String eyebrow;
  final String title;
  final String subtitle;
  final List<Widget> children;

  static const _routes = [
    AppRoutes.dashboard,
    AppRoutes.pantry,
    AppRoutes.constraints,
    AppRoutes.recommendations,
  ];

  @override
  Widget build(BuildContext context) {
    return GrainBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: SafeArea(
          bottom: false,
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(24, 22, 24, 34),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 600),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(
                          Icons.spa_outlined,
                          color: AppPalette.olive,
                          size: 23,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'CRAVEWISE',
                            style: Theme.of(context).textTheme.labelLarge
                                ?.copyWith(
                                  letterSpacing: 2,
                                  color: AppPalette.olive,
                                ),
                          ),
                        ),
                        IconButton(
                          tooltip: 'Settings',
                          onPressed: currentRoute == AppRoutes.settings
                              ? null
                              : () => Navigator.pushNamed(
                                  context,
                                  AppRoutes.settings,
                                ),
                          icon: const Icon(
                            Icons.settings_outlined,
                            color: AppPalette.olive,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 37),
                    Text(
                      eyebrow.toUpperCase(),
                      style: Theme.of(context).textTheme.labelLarge?.copyWith(
                        color: AppPalette.amber,
                        letterSpacing: 2,
                      ),
                    ),
                    const SizedBox(height: 8),
                    Text(
                      title,
                      style: Theme.of(context).textTheme.headlineLarge,
                    ),
                    const SizedBox(height: 8),
                    Text(
                      subtitle,
                      style: Theme.of(
                        context,
                      ).textTheme.bodyLarge?.copyWith(color: AppPalette.muted),
                    ),
                    const SizedBox(height: 28),
                    ...children,
                  ],
                ),
              ),
            ),
          ),
        ),
        bottomNavigationBar: NavigationBar(
          selectedIndex: _routes
              .indexOf(currentRoute)
              .clamp(0, _routes.length - 1),
          onDestinationSelected: (index) {
            final route = _routes[index];
            if (route != currentRoute) {
              Navigator.pushReplacementNamed(context, route);
            }
          },
          destinations: const [
            NavigationDestination(
              icon: Icon(Icons.home_outlined),
              selectedIcon: Icon(Icons.home),
              label: 'Home',
            ),
            NavigationDestination(
              icon: Icon(Icons.kitchen_outlined),
              selectedIcon: Icon(Icons.kitchen),
              label: 'Pantry',
            ),
            NavigationDestination(
              icon: Icon(Icons.tune_outlined),
              selectedIcon: Icon(Icons.tune),
              label: 'Your needs',
            ),
            NavigationDestination(
              icon: Icon(Icons.restaurant_menu_outlined),
              selectedIcon: Icon(Icons.restaurant_menu),
              label: 'Meals',
            ),
          ],
        ),
      ),
    );
  }
}
