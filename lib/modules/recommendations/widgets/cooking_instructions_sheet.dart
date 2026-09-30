import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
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
      backgroundColor: AppPalette.parchment,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(8)),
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
          padding: const EdgeInsets.fromLTRB(24, 12, 24, 32),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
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
              Text(meal.name, style: textTheme.headlineSmall),
              const SizedBox(height: 8),
              Text(
                '${meal.prepMinutes} min · ${meal.servings} ${meal.servings == 1 ? 'serving' : 'servings'}',
              ),
              const SizedBox(height: 20),
              if (meal.coveredIngredients.isNotEmpty) ...[
                Text('From your pantry', style: textTheme.titleMedium),
                for (final item in meal.coveredIngredients)
                  Text('${item.displayName} · ${item.quantity} ${item.unit}'),
                const SizedBox(height: 16),
              ],
              if (meal.missingIngredients.isNotEmpty) ...[
                Text('To pick up', style: textTheme.titleMedium),
                for (final item in meal.missingIngredients)
                  Text(
                    '${item.displayName} · ${item.quantity} ${item.unit} · ${item.formattedCost}',
                  ),
                const SizedBox(height: 16),
              ],
              Text('Instructions', style: textTheme.titleMedium),
              const SizedBox(height: 8),
              SelectableText(
                meal.instructions.isEmpty
                    ? 'Instructions are not available for this recipe yet.'
                    : meal.instructions,
              ),
              const SizedBox(height: 24),
              OutlinedButton.icon(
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
                duration: const Duration(milliseconds: 180),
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
