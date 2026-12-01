import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';

import '../../../shared/theme/app_theme.dart';
import '../models/pantry_ingredient.dart';
import 'ingredient_advice.dart';

class IngredientTile extends StatelessWidget {
  const IngredientTile({
    super.key,
    required this.ingredient,
    required this.selected,
    required this.onTap,
  });

  final PantryIngredient ingredient;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      selected: selected,
      button: true,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(4),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 48),
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 2),
            child: Row(
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        ingredient.displayName,
                        style: Theme.of(context).textTheme.titleMedium
                            ?.copyWith(
                              color: selected
                                  ? AppPalette.olive
                                  : AppPalette.charcoal,
                              fontWeight: selected
                                  ? FontWeight.w700
                                  : FontWeight.w400,
                            ),
                      ),
                      if (ingredient.aliases.isNotEmpty)
                        Text(
                          ingredient.aliases.take(3).join(' · '),
                          style: Theme.of(context).textTheme.bodySmall,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                    ],
                  ),
                ),
                if (ingredient.aliases.isNotEmpty ||
                    ingredient.relatedForms.isNotEmpty ||
                    ingredient.substitutionAdvice.isNotEmpty)
                  IconButton(
                    tooltip: 'About ${ingredient.displayName}',
                    icon: const Icon(Icons.info_outline, size: 20),
                    onPressed: () => showModalBottomSheet<void>(
                      context: context,
                      isScrollControlled: true,
                      useSafeArea: true,
                      builder: (context) => SingleChildScrollView(
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              ingredient.displayName,
                              style: Theme.of(context).textTheme.titleLarge,
                            ),
                            Text(ingredient.category),
                            if (ingredient.displayName.toLowerCase() !=
                                ingredient.name.toLowerCase())
                              Text('Catalog name: ${ingredient.name}'),
                            const SizedBox(height: 12),
                            if (ingredient.aliases.isNotEmpty)
                              Text(
                                'Search names: ${ingredient.aliases.join(', ')}',
                              ),
                            if (ingredient.relatedForms.isNotEmpty) ...[
                              const SizedBox(height: 12),
                              Text(
                                'Related forms: ${ingredient.relatedForms.join(', ')}',
                              ),
                              const Text(
                                'Select each form separately. Related forms do not count as exact pantry matches.',
                              ),
                            ],
                            for (final advice in ingredient.substitutionAdvice)
                              IngredientAdviceCard(advice: advice),
                            Align(
                              alignment: Alignment.centerRight,
                              child: TextButton(
                                onPressed: () => Navigator.pop(context),
                                child: const Text('Close'),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                AnimatedContainer(
                  duration: AppMotion.duration(context, 200),
                  curve: Curves.easeInOut,
                  padding: const EdgeInsets.all(4),
                  decoration: BoxDecoration(
                    color: selected
                        ? AppPalette.olive.withValues(alpha: 0.12)
                        : Colors.transparent,
                    borderRadius: BorderRadius.circular(4),
                  ),
                  child: AnimatedSwitcher(
                    duration: AppMotion.duration(context, 200),
                    transitionBuilder: (child, animation) =>
                        ScaleTransition(scale: animation, child: child),
                    child: Icon(
                      selected ? Icons.check_box : Icons.add_box_outlined,
                      key: ValueKey<bool>(selected),
                      color: selected ? AppPalette.olive : AppPalette.amber,
                      size: 20,
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
