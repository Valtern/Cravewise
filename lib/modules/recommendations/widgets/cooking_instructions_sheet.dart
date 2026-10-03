import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
import '../../../shared/widgets/app_panel.dart';
import '../models/recommendation_response.dart';
import '../services/tutorial_links.dart';

class CookingInstructionsSheet extends ConsumerStatefulWidget {
  const CookingInstructionsSheet({super.key, required this.meal});

  final MealRecommendation meal;

  static Future<void> show(BuildContext context, MealRecommendation meal) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      useRootNavigator: true,
      sheetAnimationStyle: MediaQuery.disableAnimationsOf(context)
          ? AnimationStyle.noAnimation
          : null,
      backgroundColor: AppPalette.parchment,
      clipBehavior: Clip.antiAlias,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      builder: (_) => CookingInstructionsSheet(meal: meal),
    );
  }

  @override
  ConsumerState<CookingInstructionsSheet> createState() =>
      _CookingInstructionsSheetState();
}

class _CookingInstructionsSheetState
    extends ConsumerState<CookingInstructionsSheet> {
  bool _opening = false;
  String? _launchError;

  Future<void> _openTutorial() async {
    setState(() {
      _opening = true;
      _launchError = null;
    });
    var opened = false;
    try {
      opened = await ref.read(tutorialLauncherProvider)(
        youtubeSearchUri(widget.meal.name),
      );
    } catch (_) {
      // Missing handlers and platform failures are recoverable in this view.
    }
    if (!mounted) return;
    setState(() {
      _opening = false;
      if (!opened) _launchError = 'Could not open YouTube. Please try again.';
    });
  }

  @override
  Widget build(BuildContext context) {
    final meal = widget.meal;
    final textTheme = Theme.of(context).textTheme;
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.85,
      minChildSize: 0.45,
      maxChildSize: 0.95,
      builder: (context, scroll) => GrainBackground(
        child: SingleChildScrollView(
          controller: scroll,
          padding: const EdgeInsets.fromLTRB(18, 8, 18, 28),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: AppPalette.line,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Cooking Instructions',
                      style: textTheme.titleLarge,
                    ),
                  ),
                  IconButton(
                    tooltip: 'Close cooking instructions',
                    onPressed: () => Navigator.pop(context),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Text(meal.name, style: textTheme.headlineMedium),
              const SizedBox(height: 8),
              Text(
                '${meal.prepMinutes} min · ${meal.servings} ${meal.servings == 1 ? 'serving' : 'servings'} · ${meal.formattedCost} additional',
              ),
              const SizedBox(height: 20),
              Text('Ingredients', style: textTheme.titleMedium),
              const SizedBox(height: 8),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: AppPanel(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('From your pantry', style: textTheme.labelLarge),
                          const SizedBox(height: 8),
                          if (meal.coveredIngredients.isEmpty)
                            const Text('None yet'),
                          for (final item in meal.coveredIngredients)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: _IngredientLine(
                                icon: Icons.check_box,
                                name: item.displayName,
                                detail: '${item.quantity} ${item.unit}',
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: AppPanel(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('To pick up', style: textTheme.labelLarge),
                          const SizedBox(height: 8),
                          if (meal.missingIngredients.isEmpty)
                            const Text('Nothing to purchase'),
                          for (final item in meal.missingIngredients)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: _IngredientLine(
                                icon: Icons.check_box_outline_blank,
                                name: item.displayName,
                                detail:
                                    '${item.quantity} ${item.unit} · ${item.formattedCost}',
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 18),
              Text('Instructions', style: textTheme.titleMedium),
              const SizedBox(height: 8),
              SelectableText(
                meal.instructions.isEmpty
                    ? 'Instructions are not available for this recipe yet.'
                    : meal.instructions,
              ),
              const SizedBox(height: 24),
              FilledButton.icon(
                onPressed: _opening ? null : _openTutorial,
                icon: const Icon(Icons.open_in_new, size: 18),
                label: Text(
                  _opening ? 'Opening YouTube…' : 'Search tutorials on YouTube',
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Searches by recipe name. Videos are not curated by CraveWise.',
                style: textTheme.bodySmall,
              ),
              AnimatedSize(
                duration: AppMotion.duration(context, 180),
                child: _launchError == null
                    ? const SizedBox.shrink()
                    : Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          _launchError!,
                          style: const TextStyle(color: AppPalette.olive),
                        ),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _IngredientLine extends StatelessWidget {
  const _IngredientLine({
    required this.icon,
    required this.name,
    required this.detail,
  });
  final IconData icon;
  final String name;
  final String detail;
  @override
  Widget build(BuildContext context) => Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Icon(icon, size: 14, color: AppPalette.olive),
      const SizedBox(width: 5),
      Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              name,
              style: Theme.of(
                context,
              ).textTheme.bodyMedium?.copyWith(color: AppPalette.charcoal),
            ),
            Text(
              detail,
              style: Theme.of(
                context,
              ).textTheme.bodySmall?.copyWith(color: AppPalette.muted),
            ),
          ],
        ),
      ),
    ],
  );
}
