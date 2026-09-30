import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../auth/providers/auth_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../widgets/dashboard_hero.dart';
import '../widgets/summary_tile.dart';

class DashboardPage extends ConsumerWidget {
  const DashboardPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final pantryCount = ref.watch(pantryProvider).length;
    final customer = ref.watch(authProvider).customer;
    final constraints = ref.watch(constraintsProvider);
    final restrictions = constraints.restrictions.isEmpty
        ? 'No restrictions selected'
        : constraints.restrictions.map(formatRestrictionLabel).join('  ·  ');

    return AppScaffold(
      currentRoute: AppRoutes.dashboard,
      eyebrow: customer == null
          ? 'Welcome home'
          : 'Welcome home, ${customer.name}',
      title: 'A better plate, made simple.',
      subtitle: 'Use what is on hand and keep the rest within reach.',
      children: [
        const DashboardHero(),
        const SizedBox(height: 30),
        const SectionHeading(title: 'Your starting point'),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: SummaryTile(
                icon: Icons.kitchen_outlined,
                value: '$pantryCount',
                label: 'Pantry items',
              ),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: SummaryTile(
                icon: Icons.account_balance_wallet_outlined,
                value: 'NT\$${constraints.budget}',
                label: 'Meal budget',
              ),
            ),
          ],
        ),
        const SizedBox(height: 10),
        AppPanel(
          child: Row(
            children: [
              const Icon(Icons.tune_outlined),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Food needs',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    Text(
                      restrictions,
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 27),
        Text(
          '01  Add ingredients    →    02  Set your needs    →    03  Explore',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      ],
    );
  }
}
