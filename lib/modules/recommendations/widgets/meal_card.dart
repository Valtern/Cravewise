import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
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
    this.animateEntrance = true,
    this.initiallyExpanded = false,
    this.onExpansionChanged,
  });
  final MealRecommendation meal;
  final int number;
  final Duration animationDelay;
  final bool animateEntrance;
  final bool initiallyExpanded;
  final ValueChanged<bool>? onExpansionChanged;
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
    _expandedDetails = widget.initiallyExpanded;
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
  }

  bool _started = false;
  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (!widget.animateEntrance || MediaQuery.disableAnimationsOf(context)) {
      _entrance.value = 1;
    } else if (!_started) {
      _entrance.forward();
    }
    _started = true;
  }

  @override
  void dispose() {
    _entrance.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final meal = widget.meal;
    return AnimatedBuilder(
      animation: _progress,
      builder: (context, child) => Opacity(
        opacity: _progress.value,
        child: Transform.translate(
          offset: Offset(0, (1 - _progress.value) * 10),
          child: child,
        ),
      ),
      child: AppPanel(
        padding: const EdgeInsets.fromLTRB(12, 10, 8, 8),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    meal.name,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                ),
                IconButton(
                  tooltip: 'Open ${meal.name}',
                  onPressed: () => CookingInstructionsSheet.show(context, meal),
                  icon: const Icon(Icons.chevron_right, size: 20),
                  visualDensity: VisualDensity.compact,
                ),
              ],
            ),
            Wrap(
              spacing: 12,
              runSpacing: 4,
              children: [
                _Detail(Icons.schedule_outlined, '${meal.prepMinutes} min'),
                _Detail(
                  Icons.people_outline,
                  '${meal.servings} ${meal.servings == 1 ? 'serving' : 'servings'}',
                ),
                _Detail(
                  Icons.shopping_bag_outlined,
                  '${meal.formattedCost} additional',
                ),
              ],
            ),
            const SizedBox(height: 6),
            Wrap(
              spacing: 4,
              runSpacing: 4,
              children: [
                for (final item in [
                  ...meal.coveredIngredients.map((e) => e.displayName),
                  ...meal.missingIngredients.map((e) => e.displayName),
                ].take(4))
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 7,
                      vertical: 3,
                    ),
                    decoration: BoxDecoration(
                      color: AppPalette.gold.withValues(alpha: 0.17),
                      borderRadius: BorderRadius.circular(4),
                    ),
                    child: Text(item, style: const TextStyle(fontSize: 10)),
                  ),
              ],
            ),
            const SizedBox(height: 4),
            if (meal.missingIngredients.isEmpty)
              const Text(
                '100% covered by your pantry!',
                style: TextStyle(fontSize: 11, color: AppPalette.olive),
              )
            else
              Text(
                'To pick up (${meal.missingIngredients.length}): ${meal.missingIngredients.map((e) => '${e.displayName} · ${e.formattedCost}').join(', ')}',
                style: const TextStyle(fontSize: 11, color: AppPalette.muted),
              ),
            if (meal.coveredIngredients.isNotEmpty) ...[
              InkWell(
                onTap: () {
                  setState(() => _expandedDetails = !_expandedDetails);
                  widget.onExpansionChanged?.call(_expandedDetails);
                },
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          _expandedDetails
                              ? 'Hide pantry ingredients'
                              : 'Uses ${meal.coveredIngredients.length} from your pantry',
                          style: const TextStyle(
                            fontSize: 11,
                            color: AppPalette.olive,
                          ),
                        ),
                      ),
                      Icon(
                        _expandedDetails
                            ? Icons.keyboard_arrow_up
                            : Icons.keyboard_arrow_down,
                        size: 16,
                      ),
                    ],
                  ),
                ),
              ),
              AnimatedSize(
                duration: AppMotion.duration(context, 200),
                child: _expandedDetails
                    ? Padding(
                        padding: const EdgeInsets.only(bottom: 6),
                        child: Text(
                          meal.coveredIngredients
                              .map(
                                (e) =>
                                    '${e.displayName} (${e.quantity} ${e.unit})',
                              )
                              .join(', '),
                          style: const TextStyle(fontSize: 11),
                        ),
                      )
                    : const SizedBox.shrink(),
              ),
            ],
            Align(
              alignment: Alignment.centerLeft,
              child: TextButton.icon(
                style: TextButton.styleFrom(
                  padding: EdgeInsets.zero,
                  minimumSize: const Size(0, 32),
                  tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                ),
                onPressed: () => CookingInstructionsSheet.show(context, meal),
                icon: const Icon(Icons.menu_book_outlined, size: 16),
                label: const Text(
                  'Cooking Instructions',
                  style: TextStyle(fontSize: 11),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _Detail extends StatelessWidget {
  const _Detail(this.icon, this.label);
  final IconData icon;
  final String label;
  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    children: [
      Icon(icon, size: 13, color: AppPalette.amber),
      const SizedBox(width: 4),
      Flexible(
        child: Text(
          label,
          style: const TextStyle(fontSize: 11, color: AppPalette.muted),
        ),
      ),
    ],
  );
}
