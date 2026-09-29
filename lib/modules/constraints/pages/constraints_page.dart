import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../providers/constraints_provider.dart';

class ConstraintsPage extends ConsumerWidget {
  const ConstraintsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final constraints = ref.watch(constraintsProvider);

    return AppScaffold(
      currentRoute: AppRoutes.constraints,
      eyebrow: 'Step 02 / Your needs',
      title: 'Make it work for you.',
      subtitle:
          'Set a comfortable spending limit and the foods you need to avoid.',
      children: [
        const SectionHeading(title: 'Meal budget'),
        const SizedBox(height: 12),
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.end,
                children: [
                  Text(
                    '\$${constraints.budget}',
                    style: Theme.of(context).textTheme.headlineLarge,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.only(bottom: 4),
                      child: Text(
                        'max additional cost',
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Slider(
                value: constraints.budget.toDouble(),
                min: 5,
                max: 50,
                divisions: 9,
                label: '\$${constraints.budget}',
                onChanged: (value) => ref
                    .read(constraintsProvider.notifier)
                    .setBudget(value.round()),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text('\$5', style: Theme.of(context).textTheme.bodyMedium),
                  Text('\$50', style: Theme.of(context).textTheme.bodyMedium),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 28),
        const SectionHeading(title: 'Food restrictions'),
        const SizedBox(height: 8),
        Text(
          'Select any that apply.',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        const SizedBox(height: 12),
        AppPanel(
          child: Wrap(
            spacing: 8,
            runSpacing: 6,
            children: restrictionOptions
                .map(
                  (option) => FilterChip(
                    label: Text(option),
                    selected: constraints.restrictions.contains(option),
                    checkmarkColor: AppPalette.charcoal,
                    onSelected: (_) => ref
                        .read(constraintsProvider.notifier)
                        .toggleRestriction(option),
                  ),
                )
                .toList(),
          ),
        ),
        const SizedBox(height: 28),
        AppPanel(
          color: AppPalette.gold.withValues(alpha: 0.18),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.lightbulb_outline, color: AppPalette.olive),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Coming later: cravings',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'A future update will let you describe what sounds good in your own words.',
                      style: Theme.of(context).textTheme.bodyMedium,
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 28),
        FilledButton.icon(
          onPressed: () =>
              Navigator.pushNamed(context, AppRoutes.recommendations),
          icon: const Icon(Icons.arrow_forward),
          label: const Text('Explore meal ideas'),
        ),
      ],
    );
  }
}
