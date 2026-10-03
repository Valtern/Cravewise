import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../modules/updates/widgets/settings_icon.dart';

import '../../core/routing/app_routes.dart';
import '../../modules/auth/providers/auth_provider.dart';
import '../theme/app_theme.dart';
import '../widgets/grain_background.dart';

class AppScaffold extends ConsumerWidget {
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
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    return GrainBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: SafeArea(
          bottom: false,
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(18, 8, 18, 24),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        const Icon(
                          Icons.grass,
                          color: AppPalette.olive,
                          size: 19,
                        ),
                        const SizedBox(width: 8),
                        Expanded(
                          child: Text(
                            'CRAVEWISE',
                            style: Theme.of(context).textTheme.labelLarge
                                ?.copyWith(
                                  letterSpacing: 1.2,
                                  fontSize: 11,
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
                          icon: const SettingsIcon(),
                        ),
                      ],
                    ),
                    const SizedBox(height: 12),
                    if (eyebrow.isNotEmpty)
                      Text(
                        eyebrow.toUpperCase(),
                        style: Theme.of(context).textTheme.labelLarge?.copyWith(
                          color: AppPalette.amber,
                          letterSpacing: 0.5,
                          fontSize: 11,
                        ),
                      ),
                    const SizedBox(height: 5),
                    Text(
                      title,
                      style: Theme.of(context).textTheme.headlineLarge,
                    ),
                    const SizedBox(height: 5),
                    Text(
                      subtitle,
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                    const SizedBox(height: 16),
                    if (auth.preferenceWarning != null) ...[
                      Text(auth.preferenceWarning!),
                      const Text(
                        'Reloading replaces this device’s current setup with your saved preferences.',
                        style: TextStyle(fontSize: 11),
                      ),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: TextButton(
                          onPressed: ref
                              .read(authProvider.notifier)
                              .reloadPreferences,
                          child: const Text('Reload saved setup'),
                        ),
                      ),
                      const SizedBox(height: 8),
                    ],
                    if (auth.preferenceError != null) ...[
                      Row(
                        children: [
                          Expanded(child: Text(auth.preferenceError!)),
                          TextButton(
                            onPressed: () => ref
                                .read(authProvider.notifier)
                                .flushPreferences(),
                            child: const Text('Retry save'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                    ] else if (auth.savingPreferences) ...[
                      const Text(
                        'Saving your preferences…',
                        style: TextStyle(fontSize: 11, color: AppPalette.muted),
                      ),
                      const SizedBox(height: 8),
                    ],
                    ...children,
                  ],
                ),
              ),
            ),
          ),
        ),
        bottomNavigationBar: DecoratedBox(
          decoration: const BoxDecoration(
            border: Border(top: BorderSide(color: AppPalette.line)),
          ),
          child: NavigationBar(
            labelBehavior: NavigationDestinationLabelBehavior.alwaysHide,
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
                icon: _NavItem(icon: Icons.home_outlined, label: 'Home'),
                selectedIcon: _NavItem(
                  icon: Icons.home,
                  label: 'Home',
                  active: true,
                ),
                label: 'Home',
              ),
              NavigationDestination(
                icon: _NavItem(icon: Icons.kitchen_outlined, label: 'Pantry'),
                selectedIcon: _NavItem(
                  icon: Icons.kitchen,
                  label: 'Pantry',
                  active: true,
                ),
                label: 'Pantry',
              ),
              NavigationDestination(
                icon: _NavItem(icon: Icons.tune, label: 'Your needs'),
                selectedIcon: _NavItem(
                  icon: Icons.tune,
                  label: 'Your needs',
                  active: true,
                ),
                label: 'Your needs',
              ),
              NavigationDestination(
                icon: _NavItem(icon: Icons.restaurant_menu, label: 'Meals'),
                selectedIcon: _NavItem(
                  icon: Icons.restaurant_menu,
                  label: 'Meals',
                  active: true,
                ),
                label: 'Meals',
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _NavItem extends StatelessWidget {
  const _NavItem({
    required this.icon,
    required this.label,
    this.active = false,
  });
  final IconData icon;
  final String label;
  final bool active;
  @override
  Widget build(BuildContext context) => AnimatedContainer(
    key: ValueKey('nav_${label}_$active'),
    duration: const Duration(milliseconds: 180),
    width: (MediaQuery.sizeOf(context).width / 4 - 12).clamp(60, 76),
    height: 52,
    decoration: BoxDecoration(
      color: active ? AppPalette.gold : Colors.transparent,
      borderRadius: BorderRadius.circular(5),
    ),
    child: Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Icon(icon, size: 23, color: AppPalette.charcoal),
        const SizedBox(height: 3),
        Text(
          label,
          maxLines: 1,
          style: const TextStyle(
            fontSize: 10,
            height: 1.1,
            color: AppPalette.charcoal,
            fontWeight: FontWeight.w600,
          ),
        ),
      ],
    ),
  );
}
