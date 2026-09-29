import 'package:flutter/material.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/theme/app_theme.dart';

class DashboardHero extends StatelessWidget {
  const DashboardHero({super.key});

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        color: AppPalette.olive,
        borderRadius: BorderRadius.circular(6),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(Icons.spa_outlined, color: AppPalette.gold, size: 38),
          const SizedBox(height: 22),
          Text(
            'Your next meal is closer than you think.',
            style: Theme.of(
              context,
            ).textTheme.headlineMedium?.copyWith(color: AppPalette.paper),
          ),
          const SizedBox(height: 10),
          Text(
            'A few ingredients and a little inspiration are all you need.',
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(color: AppPalette.paper),
          ),
          const SizedBox(height: 24),
          FilledButton.icon(
            style: FilledButton.styleFrom(
              backgroundColor: AppPalette.gold,
              foregroundColor: AppPalette.charcoal,
            ),
            onPressed: () => Navigator.pushNamed(context, AppRoutes.pantry),
            icon: const Icon(Icons.arrow_forward),
            label: const Text('Find meals'),
          ),
        ],
      ),
    );
  }
}
