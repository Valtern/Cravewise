import 'package:flutter/material.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../models/meal.dart';

class MealCard extends StatelessWidget {
  const MealCard({super.key, required this.meal, required this.number});

  final Meal meal;
  final int number;

  @override
  Widget build(BuildContext context) {
    return AppPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Container(
                width: 40,
                height: 40,
                alignment: Alignment.center,
                decoration: BoxDecoration(
                  color: AppPalette.gold,
                  borderRadius: BorderRadius.circular(4),
                ),
                child: Text(
                  number.toString().padLeft(2, '0'),
                  style: Theme.of(context).textTheme.labelLarge,
                ),
              ),
              const Spacer(),
              const Icon(Icons.restaurant_menu, color: AppPalette.olive),
            ],
          ),
          const SizedBox(height: 16),
          Text(meal.name, style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 6),
          Text(meal.description, style: Theme.of(context).textTheme.bodyMedium),
          const SizedBox(height: 18),
          const Divider(height: 1),
          const SizedBox(height: 14),
          Wrap(
            spacing: 16,
            runSpacing: 8,
            children: [
              _Detail(
                icon: Icons.shopping_bag_outlined,
                label: '+\$${meal.additionalCost} est.',
              ),
              _Detail(
                icon: Icons.schedule_outlined,
                label: '${meal.preparationMinutes} min',
              ),
              _Detail(
                icon: Icons.auto_awesome_outlined,
                label: meal.difficulty,
              ),
            ],
          ),
          const SizedBox(height: 14),
          Text(
            'To pick up: ${meal.missingIngredients.join(', ')}',
            style: Theme.of(
              context,
            ).textTheme.bodyMedium?.copyWith(color: AppPalette.olive),
          ),
        ],
      ),
    );
  }
}

class _Detail extends StatelessWidget {
  const _Detail({required this.icon, required this.label});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 16, color: AppPalette.muted),
        const SizedBox(width: 5),
        Text(label, style: Theme.of(context).textTheme.bodyMedium),
      ],
    );
  }
}
