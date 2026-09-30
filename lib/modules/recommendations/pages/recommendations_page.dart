import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../../../shared/widgets/scroll_index_list.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../providers/recommendations_provider.dart';
import '../widgets/meal_card.dart';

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
    final pantryCount = ref.watch(pantryProvider).length;
    final constraints = ref.watch(constraintsProvider);

    return AppScaffold(
      currentRoute: AppRoutes.recommendations,
      eyebrow: 'Step 03 / Inspiration',
      title: 'Feasible meal ideas.',
      subtitle:
          'Deterministic meal plans evaluated by your pantry, budget, and food restrictions.',
      children: [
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
                      label: constraints.budget == 0
                          ? 'NT\$0 budget (pantry only)'
                          : 'NT\$${constraints.budget} max spend',
                    ),
                    if (constraints.restrictions.isNotEmpty)
                      _ParamBadge(
                        icon: Icons.tune_outlined,
                        label:
                            '${constraints.restrictions.length} restrictions',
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
                onPressed: state.isLoading || state.isRateLimited
                    ? null
                    : () => ref
                          .read(recommendationsProvider.notifier)
                          .fetchRecommendations(force: true),
              ),
            ],
          ),
        ),

        // Stale warning banner if user changed inputs
        if (state.isStale && !state.isLoading) ...[
          const SizedBox(height: 14),
          AppPanel(
            color: AppPalette.gold.withValues(alpha: 0.22),
            padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
            child: Row(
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
                TextButton(
                  onPressed: () => ref
                      .read(recommendationsProvider.notifier)
                      .fetchRecommendations(force: true),
                  child: const Text('Update now'),
                ),
              ],
            ),
          ),
        ],

        const SizedBox(height: 24),

        // Result content with smooth AnimatedSwitcher
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 280),
          child: _buildStateContent(context, state),
        ),
      ],
    );
  }

  Widget _buildStateContent(BuildContext context, RecommendationsState state) {
    if (state.isLoading) {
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
                'Evaluating feasible recipes...',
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

    if (state.isError) {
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
                    'No matching meals found',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              'No recipes in the current catalog are feasible with your pantry items, budget, and dietary restrictions.',
              style: Theme.of(context).textTheme.bodyMedium,
            ),
            const SizedBox(height: 16),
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
                  const _TipItem('Increase your maximum spending budget.'),
                  const _TipItem('Add more common items to your pantry.'),
                  const _TipItem('Relax some dietary restrictions.'),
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

    final meals = response.recommendations;
    final totalFeasible = response.totalFeasible;

    return Column(
      key: const ValueKey('rec_results'),
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SectionHeading(
          title: 'Feasible meals',
          trailing: '$totalFeasible feasible',
        ),
        const SizedBox(height: 4),
        Text(
          'Ranked deterministically by lowest additional cost, then fewest missing ingredients.',
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(fontSize: 13),
        ),
        const SizedBox(height: 14),
        ScrollIndexList(
          key: ObjectKey(response),
          pageSize: 5,
          maxHeight: (MediaQuery.sizeOf(context).height * 0.65).clamp(
            260,
            1000,
          ),
          spacing: 14,
          children: [
            for (var index = 0; index < meals.length; index++)
              MealCard(
                key: ValueKey(meals[index].id),
                meal: meals[index],
                number: index + 1,
                animationDelay: Duration(milliseconds: index.clamp(0, 10) * 35),
              ),
          ],
        ),
        const SizedBox(height: 16),
        Center(
          child: Text(
            'Costs are synthetic development estimates proportional to ingredient consumption in TWD.',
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
