import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../auth/providers/auth_provider.dart';

class DashboardPage extends ConsumerWidget {
  const DashboardPage({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) => AppScaffold(
    currentRoute: AppRoutes.dashboard,
    eyebrow: 'Welcome home,',
    title: ref.watch(authProvider).customer?.name ?? 'Your kitchen',
    subtitle: 'Ready to turn your ingredients into something delicious?',
    children: [
      const SizedBox(height: 18),
      for (final action in const [
        (
          Icons.kitchen_outlined,
          'My pantry',
          'Manage what you have',
          AppRoutes.pantry,
        ),
        (
          Icons.tune,
          'Set your needs',
          'Budget and food preferences',
          AppRoutes.constraints,
        ),
        (
          Icons.restaurant_menu,
          'Find meals',
          'Get personalized recommendations',
          AppRoutes.recommendations,
        ),
        (
          Icons.settings_outlined,
          'Settings',
          'Manage your account',
          AppRoutes.settings,
        ),
      ]) ...[
        Material(
          color: Colors.transparent,
          child: InkWell(
            borderRadius: BorderRadius.circular(6),
            onTap: () => Navigator.pushNamed(context, action.$4),
            child: AppPanel(
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 18),
              child: Row(
                children: [
                  Icon(action.$1, size: 28, color: AppPalette.amber),
                  const SizedBox(width: 16),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          action.$2,
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        const SizedBox(height: 3),
                        Text(
                          action.$3,
                          style: Theme.of(context).textTheme.bodyMedium,
                        ),
                      ],
                    ),
                  ),
                  const Icon(Icons.chevron_right, size: 20),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 10),
      ],
    ],
  );
}
