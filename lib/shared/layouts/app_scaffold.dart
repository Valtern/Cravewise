import 'package:flutter/material.dart';
import '../theme/app_motion.dart';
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

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    final body = SafeArea(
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
                    const Icon(Icons.grass, color: AppPalette.olive, size: 19),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'CRAVEWISE',
                        style: Theme.of(context).textTheme.labelLarge?.copyWith(
                          letterSpacing: 1.2,
                          fontSize: 11,
                          color: AppPalette.olive,
                        ),
                      ),
                    ),
                    AnimatedSwitcher(
                      duration: AppMotion.duration(context, 180),
                      child: auth.savingPreferences
                          ? Semantics(
                              key: ValueKey('preferences_saving'),
                              liveRegion: true,
                              label: 'Saving your preferences',
                              child: const Text(
                                'Saving…',
                                style: TextStyle(
                                  fontSize: 11,
                                  color: AppPalette.muted,
                                ),
                              ),
                            )
                          : const SizedBox.shrink(),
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
                Text(title, style: Theme.of(context).textTheme.headlineLarge),
                const SizedBox(height: 5),
                Text(subtitle, style: Theme.of(context).textTheme.bodyMedium),
                const SizedBox(height: 16),
                AnimatedSize(
                  duration: AppMotion.duration(context, 180),
                  alignment: Alignment.topLeft,
                  child: Semantics(
                    liveRegion: true,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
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
                        ],
                      ],
                    ),
                  ),
                ),
                ...children,
              ],
            ),
          ),
        ),
      ),
    );
    if (PrimaryContent.maybeOf(context) != null) return body;
    return GrainBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: body,
        bottomNavigationBar: PrimaryNavigationBar(
          currentRoute: currentRoute,
          onSelected: (route) {
            if (route != currentRoute) {
              Navigator.pushReplacementNamed(context, route);
            }
          },
        ),
      ),
    );
  }
}

/// Screens keep their existing content; the primary shell owns the environment.
class PrimaryContent extends InheritedWidget {
  const PrimaryContent({super.key, required super.child});
  static PrimaryContent? maybeOf(BuildContext context) =>
      context.dependOnInheritedWidgetOfExactType<PrimaryContent>();
  @override
  bool updateShouldNotify(PrimaryContent oldWidget) => false;
}

class PrimaryNavigationBar extends StatelessWidget {
  const PrimaryNavigationBar({
    super.key,
    required this.currentRoute,
    required this.onSelected,
  });
  final String currentRoute;
  final ValueChanged<String> onSelected;

  static double _itemHeight(BuildContext context) {
    final labelSize = MediaQuery.textScalerOf(context).scale(10);
    if (labelSize <= 10) return 52;
    return (31 + labelSize * 2.2).clamp(52, double.infinity);
  }

  @override
  Widget build(BuildContext context) => DecoratedBox(
    key: const ValueKey('farm_navigation_ground'),
    // The shared landscape continues through the bar and system-safe area.
    decoration: BoxDecoration(
      border: Border(
        top: BorderSide(color: AppPalette.olive.withValues(alpha: 0.14)),
      ),
    ),
    child: NavigationBar(
      height: _itemHeight(context) + 12,
      backgroundColor: Colors.transparent,
      surfaceTintColor: Colors.transparent,
      elevation: 0,
      animationDuration: AppMotion.duration(context, 180),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysHide,
      selectedIndex: AppRoutes.primary
          .indexOf(currentRoute)
          .clamp(0, AppRoutes.primary.length - 1),
      onDestinationSelected: (index) => onSelected(AppRoutes.primary[index]),
      destinations: const [
        NavigationDestination(
          icon: _NavItem(icon: Icons.home_outlined, label: 'Home'),
          selectedIcon: _NavItem(icon: Icons.home, label: 'Home', active: true),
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
  );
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
    duration: AppMotion.duration(context, 180),
    width: (MediaQuery.sizeOf(context).width / 4 - 12).clamp(60, 76),
    height: PrimaryNavigationBar._itemHeight(context),
    decoration: BoxDecoration(
      color: Colors.transparent,
      border: Border.all(
        color: active ? AppPalette.amber : Colors.transparent,
        width: 1.2,
      ),
      borderRadius: BorderRadius.circular(7),
    ),
    child: Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Icon(icon, size: active ? 25 : 23, color: AppPalette.charcoal),
        const SizedBox(height: 3),
        Text(
          label,
          maxLines: MediaQuery.textScalerOf(context).scale(10) > 10 ? 2 : 1,
          textAlign: TextAlign.center,
          style: TextStyle(
            fontSize: 10,
            height: 1.1,
            color: AppPalette.charcoal,
            fontWeight: active ? FontWeight.w800 : FontWeight.w500,
          ),
        ),
      ],
    ),
  );
}
