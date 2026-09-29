import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../providers/recommendations_provider.dart';
import '../widgets/meal_card.dart';

class RecommendationsPage extends ConsumerWidget {
  const RecommendationsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final recommendations = ref.watch(recommendationsProvider);

    return AppScaffold(
      currentRoute: AppRoutes.recommendations,
      eyebrow: 'Step 03 / Inspiration',
      title: 'Something good is cooking.',
      subtitle: 'A few simple ideas for the days you need a starting point.',
      children: [
        AppPanel(
          color: AppPalette.gold.withValues(alpha: 0.18),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Icon(Icons.info_outline, color: AppPalette.olive),
              const SizedBox(width: 12),
              Expanded(
                child: Text(
                  'Preview meals: these examples are not filtered by your pantry, budget or restrictions yet.',
                  style: Theme.of(
                    context,
                  ).textTheme.bodyMedium?.copyWith(color: AppPalette.charcoal),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 28),
        const SectionHeading(title: 'Meal ideas', trailing: 'Sample list'),
        const SizedBox(height: 14),
        recommendations.when(
          loading: () => const Center(
            child: Padding(
              padding: EdgeInsets.all(32),
              child: CircularProgressIndicator(),
            ),
          ),
          error: (error, stackTrace) => AppPanel(
            child: Column(
              children: [
                const Text('Could not load meal ideas.'),
                const SizedBox(height: 8),
                TextButton(
                  onPressed: () => ref.invalidate(recommendationsProvider),
                  child: const Text('Try again'),
                ),
              ],
            ),
          ),
          data: (meals) => meals.isEmpty
              ? const AppPanel(
                  child: Text('No meal ideas available right now.'),
                )
              : Column(
                  children: [
                    for (var index = 0; index < meals.length; index++) ...[
                      MealCard(meal: meals[index], number: index + 1),
                      if (index < meals.length - 1) const SizedBox(height: 12),
                    ],
                  ],
                ),
        ),
      ],
    );
  }
}
