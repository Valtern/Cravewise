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

  static const _budgetPresets = [0, 50, 100, 200];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final constraints = ref.watch(constraintsProvider);

    return AppScaffold(
      currentRoute: AppRoutes.constraints,
      eyebrow: 'Step 02 / Your needs',
      title: 'Make it work for you.',
      subtitle:
          'Set a comfortable spending limit in TWD and the foods you want to avoid.',
      children: [
        const SectionHeading(title: 'Meal budget'),
        const SizedBox(height: 12),
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.baseline,
                textBaseline: TextBaseline.alphabetic,
                children: [
                  AnimatedSwitcher(
                    duration: const Duration(milliseconds: 200),
                    transitionBuilder: (child, animation) => FadeTransition(
                      opacity: animation,
                      child: child,
                    ),
                    child: Text(
                      'NT\$${constraints.budget}',
                      key: ValueKey<int>(constraints.budget),
                      style: Theme.of(context).textTheme.headlineLarge,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      constraints.budget == 0
                          ? 'pantry only (zero additional spend)'
                          : 'max additional cost (TWD)',
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                            color: constraints.budget == 0
                                ? AppPalette.olive
                                : AppPalette.muted,
                            fontWeight: constraints.budget == 0
                                ? FontWeight.w700
                                : FontWeight.w500,
                          ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Slider(
                value: constraints.budget.toDouble(),
                min: 0,
                max: 300,
                divisions: 30,
                label: 'NT\$${constraints.budget}',
                onChanged: (value) => ref
                    .read(constraintsProvider.notifier)
                    .setBudget(value.round()),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  Text(
                    'NT\$0',
                    style: Theme.of(context)
                        .textTheme
                        .bodyMedium
                        ?.copyWith(fontSize: 12),
                  ),
                  Text(
                    'NT\$300',
                    style: Theme.of(context)
                        .textTheme
                        .bodyMedium
                        ?.copyWith(fontSize: 12),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Wrap(
                spacing: 8,
                runSpacing: 4,
                children: _budgetPresets.map((preset) {
                  final isSelected = constraints.budget == preset;
                  return ChoiceChip(
                    label: Text(preset == 0 ? 'NT\$0 (Pantry only)' : 'NT\$$preset'),
                    selected: isSelected,
                    onSelected: (_) =>
                        ref.read(constraintsProvider.notifier).setBudget(preset),
                  );
                }).toList(),
              ),
            ],
          ),
        ),
        const SizedBox(height: 28),
        SectionHeading(
          title: 'Food restrictions',
          trailing: constraints.restrictions.isNotEmpty
              ? '${constraints.restrictions.length} active'
              : null,
        ),
        const SizedBox(height: 8),
        Text(
          'Select any diets or ingredients to exclude. Recipes containing them will be omitted by the recommendation engine.',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        const SizedBox(height: 12),
        AppPanel(
          child: Wrap(
            spacing: 8,
            runSpacing: 6,
            children: supportedRestrictions.map((option) {
              final isSelected =
                  constraints.restrictions.contains(option.canonicalKey);
              return FilterChip(
                key: ValueKey('restriction_${option.canonicalKey}'),
                label: Text(option.label),
                selected: isSelected,
                checkmarkColor: AppPalette.charcoal,
                onSelected: (_) => ref
                    .read(constraintsProvider.notifier)
                    .toggleRestriction(option.canonicalKey),
              );
            }).toList(),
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
                      'Coming in Phase 2: Cravings',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      'A future update will let you describe what sounds good in your own words with semantic matching.',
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
