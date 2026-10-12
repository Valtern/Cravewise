import 'package:flutter/material.dart';

import '../../../shared/widgets/app_panel.dart';
import '../models/recommendation_response.dart';

class RecipeDiscoverySummary extends StatelessWidget {
  const RecipeDiscoverySummary({
    super.key,
    required this.discovery,
    required this.matches,
    required this.unlimited,
  });
  final RecipeDiscovery discovery;
  final int matches;
  final bool unlimited;

  static const _categories = {
    'main': 'Main dishes',
    'breakfast': 'Breakfast',
    'side': 'Side dishes',
    'snack': 'Snacks',
    'dessert': 'Desserts',
    'beverage': 'Drinks',
    'component': 'Cooking preparations',
    'unreviewed': 'Other recipes',
  };
  static const _reasons = {
    'restrictions_or_exclusions': 'Food restrictions or excluded ingredients',
    'cook_now': 'Required ingredients are missing from your pantry',
    'unknown_quantity': 'Missing amounts needed to estimate a cost',
    'invalid_quantity': 'Amounts need review',
    'unsupported_unit': 'Units cannot be costed',
    'unpriced': 'Missing compatible price evidence',
    'over_budget': 'Estimated cost exceeds your budget',
  };

  @override
  Widget build(BuildContext context) => AppPanel(
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          '${discovery.catalogTotal} in the catalog · '
          '${discovery.categoryTotal} in this category · $matches matches',
          key: const ValueKey('catalog_discovery_counts'),
        ),
        Material(
          type: MaterialType.transparency,
          child: ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('About these results'),
            children: [
              if (discovery.catalogTotal > discovery.categoryTotal)
                Text(
                  '${discovery.catalogTotal - discovery.categoryTotal} recipes are in other categories. '
                  'Choose All recipes to explore the complete catalog.',
                ),
              if (discovery.excluded.isNotEmpty) ...[
                const Text('First reason each excluded recipe is hidden:'),
                for (final entry in discovery.excluded.entries)
                  Align(
                    alignment: Alignment.centerLeft,
                    child: Text(
                      '${entry.value} — ${_reasons[entry.key] ?? 'Needs review'}',
                    ),
                  ),
              ],
              if (unlimited)
                const Text(
                  'No limit includes recipes whose costs are unavailable.',
                ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 12,
                runSpacing: 4,
                children: [
                  for (final entry in discovery.categories.entries)
                    Text(
                      '${_categories[entry.key] ?? entry.key}: ${entry.value}',
                    ),
                ],
              ),
            ],
          ),
        ),
      ],
    ),
  );
}
