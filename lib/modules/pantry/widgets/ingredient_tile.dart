import 'package:flutter/material.dart';

import '../../../shared/theme/app_theme.dart';
import '../models/pantry_ingredient.dart';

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
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(4),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 10, horizontal: 4),
        child: Row(
          children: [
            Expanded(
              child: Text(
                ingredient.displayName,
                style: Theme.of(context).textTheme.titleMedium?.copyWith(
                      color: selected ? AppPalette.olive : AppPalette.charcoal,
                      fontWeight: selected ? FontWeight.w800 : FontWeight.w600,
                    ),
              ),
            ),
            AnimatedContainer(
              duration: const Duration(milliseconds: 200),
              curve: Curves.easeInOut,
              padding: const EdgeInsets.all(4),
              decoration: BoxDecoration(
                color: selected
                    ? AppPalette.olive.withValues(alpha: 0.12)
                    : Colors.transparent,
                borderRadius: BorderRadius.circular(4),
              ),
              child: AnimatedSwitcher(
                duration: const Duration(milliseconds: 200),
                transitionBuilder: (child, animation) => ScaleTransition(
                  scale: animation,
                  child: child,
                ),
                child: Icon(
                  selected ? Icons.check_box : Icons.add_box_outlined,
                  key: ValueKey<bool>(selected),
                  color: selected ? AppPalette.olive : AppPalette.amber,
                  size: 22,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
