import 'package:flutter/material.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../models/recommendation_response.dart';
import 'cooking_instructions_sheet.dart';

class MealCard extends StatefulWidget {
  const MealCard({
    super.key,
    required this.meal,
    required this.number,
    this.animationDelay = Duration.zero,
  });

  final MealRecommendation meal;
  final int number;
  final Duration animationDelay;

  @override
  State<MealCard> createState() => _MealCardState();
}

class _MealCardState extends State<MealCard>
    with SingleTickerProviderStateMixin {
  bool _expandedDetails = false;
  late final AnimationController _entrance;
  late final Animation<double> _progress;

  @override
  void initState() {
    super.initState();
    const duration = Duration(milliseconds: 260);
    final total = widget.animationDelay + duration;
    _entrance = AnimationController(vsync: this, duration: total);
    _progress = _entrance.drive(
      CurveTween(
        curve: Interval(
          widget.animationDelay.inMicroseconds / total.inMicroseconds,
          1,
          curve: Curves.easeOutCubic,
        ),
      ),
    );
    _entrance.forward();
  }

  @override
  void dispose() {
    _entrance.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final meal = widget.meal;
    final isPantryCovered =
        meal.missingIngredients.isEmpty || meal.additionalCostValue == 0.0;

    return AnimatedBuilder(
      animation: _progress,
      builder: (context, child) {
        final progress = _progress.value;
        return Opacity(
          opacity: progress,
          child: Transform.translate(
            offset: Offset(0, (1 - progress) * 14),
            child: child,
          ),
        );
      },
      child: AppPanel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  width: 36,
                  height: 36,
                  alignment: Alignment.center,
                  decoration: BoxDecoration(
                    color: AppPalette.gold,
                    borderRadius: BorderRadius.circular(4),
                  ),
                  child: Text(
                    widget.number.toString().padLeft(2, '0'),
                    style: Theme.of(context).textTheme.labelLarge,
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Wrap(
                    spacing: 6,
                    runSpacing: 4,
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: AppPalette.olive.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: Text(
                          meal.cuisine,
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(
                                color: AppPalette.olive,
                                fontWeight: FontWeight.w700,
                                fontSize: 12,
                              ),
                        ),
                      ),
                      // Diet labels are useful on cards; contains-* tags stay
                      // in the backend response as filtering metadata.
                      if (meal.tags.contains('vegetarian'))
                        _TagChip(label: 'Vegetarian'),
                      if (meal.tags.contains('vegan')) _TagChip(label: 'Vegan'),
                    ],
                  ),
                ),
                const Icon(
                  Icons.restaurant_menu,
                  color: AppPalette.olive,
                  size: 20,
                ),
              ],
            ),
            const SizedBox(height: 14),
            Text(meal.name, style: Theme.of(context).textTheme.titleLarge),
            if (meal.description.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                meal.description,
                style: Theme.of(context).textTheme.bodyMedium,
              ),
            ],
            const SizedBox(height: 14),
            const Divider(height: 1),
            const SizedBox(height: 12),
            Wrap(
              spacing: 16,
              runSpacing: 8,
              children: [
                _Detail(
                  icon: Icons.shopping_bag_outlined,
                  label: isPantryCovered
                      ? 'NT\$0.00 (pantry covered)'
                      : '+${meal.formattedCost} est.',
                  highlight: isPantryCovered,
                ),
                _Detail(
                  icon: Icons.schedule_outlined,
                  label: '${meal.prepMinutes} min',
                ),
                _Detail(
                  icon: Icons.people_outline,
                  label:
                      '${meal.servings} ${meal.servings == 1 ? 'serving' : 'servings'}',
                ),
              ],
            ),
            const SizedBox(height: 12),
            // Missing ingredients
            if (meal.missingIngredients.isNotEmpty) ...[
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: AppPalette.parchment.withValues(alpha: 0.6),
                  borderRadius: BorderRadius.circular(4),
                  border: Border.all(color: AppPalette.line),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'To pick up (${meal.missingIngredients.length}):',
                      style: Theme.of(context).textTheme.titleMedium?.copyWith(
                        fontSize: 13,
                        color: AppPalette.charcoal,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(
                      meal.missingIngredients
                          .map(
                            (m) =>
                                '${m.displayName} (${m.quantity} ${m.unit} · ${m.formattedCost})',
                          )
                          .join(', '),
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                        color: AppPalette.charcoal,
                        fontSize: 13,
                      ),
                    ),
                  ],
                ),
              ),
            ] else ...[
              Row(
                children: [
                  const Icon(
                    Icons.check_circle_outline,
                    color: AppPalette.olive,
                    size: 18,
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      '100% covered by your pantry!',
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                        color: AppPalette.olive,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                ],
              ),
            ],
            // Covered ingredients progressive disclosure
            if (meal.coveredIngredients.isNotEmpty) ...[
              const SizedBox(height: 8),
              InkWell(
                onTap: () =>
                    setState(() => _expandedDetails = !_expandedDetails),
                borderRadius: BorderRadius.circular(4),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 4),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Flexible(
                        child: Text(
                          _expandedDetails
                              ? 'Hide pantry ingredients'
                              : 'Uses ${meal.coveredIngredients.length} from your pantry',
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(
                                color: AppPalette.olive,
                                fontWeight: FontWeight.w600,
                                fontSize: 13,
                              ),
                        ),
                      ),
                      Icon(
                        _expandedDetails
                            ? Icons.keyboard_arrow_up
                            : Icons.keyboard_arrow_down,
                        color: AppPalette.olive,
                        size: 18,
                      ),
                    ],
                  ),
                ),
              ),
              AnimatedSize(
                duration: const Duration(milliseconds: 200),
                curve: Curves.easeInOut,
                child: _expandedDetails
                    ? Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          meal.coveredIngredients
                              .map(
                                (c) =>
                                    '${c.displayName} (${c.quantity} ${c.unit})',
                              )
                              .join(', '),
                          style: Theme.of(context).textTheme.bodyMedium
                              ?.copyWith(fontSize: 12, color: AppPalette.muted),
                        ),
                      )
                    : const SizedBox.shrink(),
              ),
            ],
            const SizedBox(height: 14),
            OutlinedButton.icon(
              onPressed: () => CookingInstructionsSheet.show(context, meal),
              icon: const Icon(Icons.menu_book_outlined, size: 18),
              label: const Text('Cooking Instructions'),
            ),
          ],
        ),
      ),
    );
  }
}

class _TagChip extends StatelessWidget {
  const _TagChip({required this.label});

  final String label;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 3),
      decoration: BoxDecoration(
        color: AppPalette.gold.withValues(alpha: 0.25),
        borderRadius: BorderRadius.circular(4),
      ),
      child: Text(
        label,
        style: Theme.of(context).textTheme.bodyMedium?.copyWith(
          color: AppPalette.charcoal,
          fontWeight: FontWeight.w600,
          fontSize: 11,
        ),
      ),
    );
  }
}

class _Detail extends StatelessWidget {
  const _Detail({
    required this.icon,
    required this.label,
    this.highlight = false,
  });

  final IconData icon;
  final String label;
  final bool highlight;

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          icon,
          size: 16,
          color: highlight ? AppPalette.olive : AppPalette.muted,
        ),
        const SizedBox(width: 5),
        Text(
          label,
          style: Theme.of(context).textTheme.bodyMedium?.copyWith(
            color: highlight ? AppPalette.olive : AppPalette.charcoal,
            fontWeight: highlight ? FontWeight.w700 : FontWeight.w500,
          ),
        ),
      ],
    );
  }
}
