import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/widgets/app_panel.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../../pantry/widgets/ingredient_advice.dart';

class PantryAdaptations extends ConsumerWidget {
  const PantryAdaptations({super.key, required this.missingNames});

  final Set<String> missingNames;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final pantry = ref.watch(pantryProvider);
    if (pantry.isEmpty || missingNames.isEmpty) return const SizedBox.shrink();
    final catalog = ref.watch(pantryCatalogProvider).valueOrNull ?? const [];
    final candidates = [
      for (final ingredient in catalog)
        if (missingNames.contains(ingredient.name))
          for (final advice in ingredient.substitutionAdvice)
            if (pantry.contains(advice.alternative))
              (ingredient: ingredient, advice: advice),
    ];
    if (candidates.isEmpty) return const SizedBox.shrink();
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: AppPanel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Possible adaptations',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const Text(
              'You have a related ingredient. Review the recipe before adapting it. '
              'The requirements and estimated cost above still use the original ingredients.',
            ),
            for (final candidate in candidates) ...[
              const SizedBox(height: 8),
              Text('For ${candidate.ingredient.displayName}'),
              IngredientAdviceCard(advice: candidate.advice),
            ],
          ],
        ),
      ),
    );
  }
}
