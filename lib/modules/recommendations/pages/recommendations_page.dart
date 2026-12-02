import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/index_navigation.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../providers/recommendations_provider.dart';
import '../widgets/incomplete_cost_section.dart';
import '../widgets/meal_results_list.dart';
import '../widgets/craving_input.dart';
import '../widgets/recipe_discovery_summary.dart';

class RecommendationsPage extends ConsumerStatefulWidget {
  const RecommendationsPage({super.key});

  @override
  ConsumerState<RecommendationsPage> createState() =>
      _RecommendationsPageState();
}

class _RecommendationsPageState extends ConsumerState<RecommendationsPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final state = ref.read(recommendationsProvider);
      if (state.isInitial || state.isStale) {
        ref.read(recommendationsProvider.notifier).fetchRecommendations();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(recommendationsProvider);
    final pantry = ref.watch(pantryProvider);
    final pantryCount = pantry.length;
    final constraints = ref.watch(constraintsProvider);
    final showPriceBrowse =
        (constraints.budget ?? 0) > 0 &&
        !constraints.cookNow &&
        !state.isStale &&
        state.response != null &&
        state.response?.cravingStatus != 'restriction_guidance' &&
        state.response?.cravingStatus != 'food_safety_guidance';

    return AppScaffold(
      currentRoute: AppRoutes.recommendations,
      eyebrow: 'Step 03 / Meals',
      title: constraints.recipeScope == 'meals'
          ? 'Meals for you'
          : 'Recipes for you',
      subtitle: constraints.cookNow
          ? 'Every required ingredient is selected. Check your available amounts before cooking.'
          : constraints.budget == null
          ? constraints.craving.isEmpty
                ? 'Recipes matching your food restrictions, with pantry matches first.'
                : 'Recipes matching your food restrictions and selected needs.'
          : 'Recipes whose estimated missing-ingredient costs fit your budget.',
      children: [
        const CravingInput(),
        if (!state.isStale && state.response?.experimentalMessage != null) ...[
          const SizedBox(height: 8),
          Text(state.response!.experimentalMessage!),
        ],
        if (!state.isStale && state.response?.cravingMessage != null) ...[
          const SizedBox(height: 8),
          Semantics(
            container: true,
            liveRegion: true,
            child: Text(state.response!.cravingMessage!),
          ),
        ],
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          key: ValueKey('recipe_scope_${constraints.recipeScope}'),
          initialValue: constraints.recipeScope,
          isExpanded: true,
          decoration: const InputDecoration(labelText: 'Recipe category'),
          items: const [
            DropdownMenuItem(
              value: 'meals',
              child: Text('Meals and breakfast'),
            ),
            DropdownMenuItem(value: 'main', child: Text('Main dishes')),
            DropdownMenuItem(value: 'breakfast', child: Text('Breakfast')),
            DropdownMenuItem(value: 'side', child: Text('Side dishes')),
            DropdownMenuItem(value: 'snack', child: Text('Snacks')),
            DropdownMenuItem(value: 'dessert', child: Text('Desserts')),
            DropdownMenuItem(value: 'beverage', child: Text('Drinks')),
            DropdownMenuItem(
              value: 'component',
              child: Text('Cooking preparations'),
            ),
            DropdownMenuItem(
              value: 'all',
              child: Text('All recipes, including preparations'),
            ),
          ],
          onChanged: (scope) {
            if (scope == null) return;
            ref.read(constraintsProvider.notifier).setRecipeScope(scope);
            ref.read(recommendationsProvider.notifier).fetchRecommendations();
          },
        ),
        const SizedBox(height: 12),
        // Active parameters summary
        AppPanel(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          color: AppPalette.paper,
          child: Row(
            children: [
              Expanded(
                child: Wrap(
                  spacing: 12,
                  runSpacing: 4,
                  children: [
                    _ParamBadge(
                      icon: Icons.kitchen_outlined,
                      label: '$pantryCount pantry items',
                    ),
                    _ParamBadge(
                      icon: Icons.account_balance_wallet_outlined,
                      label: constraints.budget == null
                          ? 'No spending limit'
                          : constraints.budget == 0
                          ? 'NT\$0 additional spending'
                          : 'NT\$${constraints.budget} max spend',
                    ),
                    if (constraints.cookNow)
                      const _ParamBadge(
                        icon: Icons.checklist,
                        label: 'Cook with what I have',
                      ),
                    if (constraints.restrictions.isNotEmpty)
                      _ParamBadge(
                        icon: Icons.tune_outlined,
                        label:
                            '${constraints.restrictions.length} ${constraints.restrictions.length == 1 ? 'restriction' : 'restrictions'}',
                      ),
                    if (state.response != null)
                      _ParamBadge(
                        icon: Icons.restaurant_menu,
                        label:
                            '${state.response!.totalFeasible} ${constraints.budget == null ? 'matching recipes' : 'within budget'}',
                      ),
                  ],
                ),
              ),
              IconButton(
                tooltip: 'Refresh recommendations',
                icon: const Icon(
                  Icons.refresh,
                  size: 20,
                  color: AppPalette.olive,
                ),
                onPressed:
                    state.isLoading ||
                        state.isLoadingMore ||
                        state.isRateLimited
                    ? null
                    : () => ref
                          .read(recommendationsProvider.notifier)
                          .fetchRecommendations(force: true),
              ),
            ],
          ),
        ),

        if (!state.isStale && state.response?.discovery != null) ...[
          const SizedBox(height: 12),
          RecipeDiscoverySummary(
            discovery: state.response!.discovery!,
            matches: state.response!.totalFeasible,
            unlimited: constraints.budget == null,
          ),
        ],

        // Stale warning banner if user changed inputs
        if (state.isStale) ...[
          const SizedBox(height: 14),
          AppPanel(
            color: AppPalette.gold.withValues(alpha: 0.22),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Icon(
                      Icons.info_outline,
                      color: AppPalette.amber,
                      size: 20,
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        'Your pantry or needs have changed. Refresh to update results.',
                        style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                          color: AppPalette.charcoal,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                    ),
                  ],
                ),
                Align(
                  alignment: AlignmentDirectional.centerEnd,
                  child: TextButton(
                    onPressed: state.isLoading || state.isRateLimited
                        ? null
                        : () => ref
                              .read(recommendationsProvider.notifier)
                              .fetchRecommendations(force: true),
                    child: const Text('Update now'),
                  ),
                ),
              ],
            ),
          ),
        ],

        const SizedBox(height: 14),

        if (state.response != null && state.isLoading) ...[
          const LinearProgressIndicator(minHeight: 2),
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 8),
            child: Text('Refreshing meals...'),
          ),
        ],
        if (state.response != null &&
            (state.isError || state.isRateLimited)) ...[
          AppPanel(
            color: AppPalette.gold.withValues(alpha: 0.22),
            child: Text(
              state.isRateLimited
                  ? 'Refresh available in ${state.remainingCooldownSeconds} seconds.'
                  : state.errorMessage ?? 'Could not refresh meals.',
            ),
          ),
          const SizedBox(height: 14),
        ],

        // Result content with smooth AnimatedSwitcher
        AnimatedSwitcher(
          key: const ValueKey('recommendation_results'),
          duration: AppMotion.duration(context, 280),
          child: _buildStateContent(context, state),
        ),
        if (showPriceBrowse) ...[
          const SizedBox(height: 24),
          IncompleteCostSection(
            key: ValueKey((
              ref.watch(recommendationsProvider.notifier),
              constraints,
              pantry,
              state.searchMode,
              state.generation,
            )),
            budget: constraints.budget!,
            hasCraving: constraints.craving.isNotEmpty,
          ),
        ],
      ],
    );
  }

  Widget _buildStateContent(BuildContext context, RecommendationsState state) {
    final cookNow = ref.watch(constraintsProvider.select((c) => c.cookNow));
    if (state.isLoading && state.response == null) {
      return AppPanel(
        key: const ValueKey('rec_loading'),
        padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 20),
        child: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const SizedBox(
                width: 32,
                height: 32,
                child: CircularProgressIndicator(strokeWidth: 2.8),
              ),
              const SizedBox(height: 16),
              Text(
                'Finding matching recipes...',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 6),
              Text(
                'Checking ingredients, calculating purchase costs, and filtering by budget.',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            ],
          ),
        ),
      );
    }

    if (state.isError && state.response == null) {
      final isRateLimit = state.isRateLimited;
      final remaining = state.remainingCooldownSeconds;

      return AppPanel(
        key: const ValueKey('rec_error'),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Icon(
                  isRateLimit ? Icons.timer_outlined : Icons.error_outline,
                  color: AppPalette.amber,
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    isRateLimit
                        ? 'Recommendation limit reached'
                        : 'Could not load recommendations',
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              state.errorMessage ??
                  'An error occurred while connecting to the recommendation service.',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            if (isRateLimit && remaining > 0) ...[
              const SizedBox(height: 8),
              Text(
                'Cooldown active: $remaining seconds remaining.',
                style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                  color: AppPalette.olive,
                  fontWeight: FontWeight.w700,
                ),
              ),
            ],
            const SizedBox(height: 16),
            FilledButton.icon(
              onPressed: isRateLimit
                  ? null
                  : () => ref
                        .read(recommendationsProvider.notifier)
                        .fetchRecommendations(force: true),
              icon: const Icon(Icons.refresh, size: 18),
              label: const Text('Try again'),
            ),
          ],
        ),
      );
    }

    final response = state.response;
    if (response == null || response.recommendations.isEmpty) {
      return AppPanel(
        key: const ValueKey('rec_empty'),
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(
                  Icons.search_off_outlined,
                  color: AppPalette.amber,
                  size: 28,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    state.pageOffset > 0
                        ? 'This recipe page is empty'
                        : 'No matching meals found',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              state.pageOffset > 0
                  ? 'The catalog may have changed. Return to the first recipes to browse the current results.'
                  : cookNow
                  ? 'No recipes have every required ingredient selected. Add specific ingredients to your pantry, including required water and seasonings, or turn off Cook with what I have in preferences.'
                  : 'No recipes match this setup. A spending limit also requires complete missing-ingredient cost estimates. Try No limit to include recipes with unavailable costs.',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 16),
            if (state.pageOffset > 0)
              OutlinedButton(
                onPressed: state.isLoading || state.isRateLimited
                    ? null
                    : () => ref
                          .read(recommendationsProvider.notifier)
                          .fetchRecommendations(force: true),
                child: const Text('First recipes'),
              ),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(
                color: AppPalette.parchment.withValues(alpha: 0.6),
                borderRadius: BorderRadius.circular(4),
                border: Border.all(color: AppPalette.line),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Ways to find meals:',
                    style: Theme.of(
                      context,
                    ).textTheme.titleMedium?.copyWith(fontSize: 14),
                  ),
                  const SizedBox(height: 6),
                  if (!cookNow)
                    const _TipItem('Increase your maximum spending budget.'),
                  const _TipItem('Add more common items to your pantry.'),
                  const _TipItem('Explore another recipe category.'),
                ],
              ),
            ),
            const SizedBox(height: 20),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton(
                    onPressed: () =>
                        Navigator.pushNamed(context, AppRoutes.pantry),
                    child: const Text('Edit pantry'),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: FilledButton(
                    onPressed: () =>
                        Navigator.pushNamed(context, AppRoutes.constraints),
                    child: const Text('Adjust budget'),
                  ),
                ),
              ],
            ),
          ],
        ),
      );
    }

    final meals = state.visibleMeals;

    return Column(
      key: const ValueKey('rec_results'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MealResultsList(
          key: ValueKey('meals_generation_${state.generation}'),
          height: (MediaQuery.sizeOf(context).height * 0.52).clamp(260, 1000),
          meals: meals,
          startNumber: (state.visiblePage - 1) * 5 + 1,
        ),
        if (state.isLoadingMore) const LinearProgressIndicator(minHeight: 2),
        AbsorbPointer(
          absorbing: state.isStale || state.isLoading || state.isLoadingMore,
          child: IndexNavigation(
            page: state.visiblePage,
            pageCount: state.pageCount,
            onPageSelected: (page) =>
                ref.read(recommendationsProvider.notifier).goToPage(page),
          ),
        ),
        Center(
          child: Text(
            'Page ${state.visiblePage} of ${state.pageCount} · Up to 5 recipes per page',
          ),
        ),
        const SizedBox(height: 12),
        Center(
          child: Text(
            'Portion estimates, not full pack checkout costs. Approximate amounts are marked; unresolved costs stay unknown.',
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
              fontSize: 12,
              color: AppPalette.muted,
            ),
          ),
        ),
      ],
    );
  }
}

class _ParamBadge extends StatelessWidget {
  const _ParamBadge({required this.icon, required this.label});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(icon, size: 14, color: AppPalette.olive),
        const SizedBox(width: 4),
        Flexible(
          child: Text(
            label,
            style: Theme.of(context).textTheme.bodyMedium?.copyWith(
              fontSize: 12,
              color: AppPalette.charcoal,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ],
    );
  }
}

class _TipItem extends StatelessWidget {
  const _TipItem(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            '• ',
            style: TextStyle(color: AppPalette.olive, height: 1.4),
          ),
          Expanded(
            child: Text(
              text,
              style: Theme.of(
                context,
              ).textTheme.bodyMedium?.copyWith(fontSize: 13),
            ),
          ),
        ],
      ),
    );
  }
}
