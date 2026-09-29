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
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(
        ingredient.name,
        style: Theme.of(context).textTheme.titleMedium,
      ),
      subtitle: Text(ingredient.category),
      trailing: Icon(
        selected ? Icons.check_box : Icons.add_box_outlined,
        color: selected ? AppPalette.olive : AppPalette.amber,
      ),
      onTap: onTap,
    );
  }
}
