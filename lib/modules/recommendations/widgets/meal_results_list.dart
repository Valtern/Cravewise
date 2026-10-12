import 'package:flutter/material.dart';

import '../models/recommendation_response.dart';
import 'meal_card.dart';

/// A lazy viewport for one page of at most five recipes.
class MealResultsList extends StatefulWidget {
  const MealResultsList({
    super.key,
    required this.meals,
    required this.height,
    this.startNumber = 1,
  });

  final List<MealRecommendation> meals;
  final double height;
  final int startNumber;

  @override
  State<MealResultsList> createState() => _MealResultsListState();
}

class _MealResultsListState extends State<MealResultsList> {
  final _controller = ScrollController(keepScrollOffset: false);
  final _expanded = <int>{};
  final _seen = <int>{};

  @override
  void didUpdateWidget(covariant MealResultsList oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.startNumber != widget.startNumber && _controller.hasClients) {
      _controller.jumpTo(0);
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: widget.height),
      child: Scrollbar(
        controller: _controller,
        child: ListView.builder(
          key: const ValueKey('meal_scroll'),
          controller: _controller,
          primary: false,
          shrinkWrap: widget.meals.length <= 5,
          itemCount: widget.meals.length.clamp(0, 5),
          itemBuilder: (_, index) {
            final meal = widget.meals[index];
            return Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: MealCard(
                key: ValueKey(meal.id),
                meal: meal,
                number: widget.startNumber + index,
                animateEntrance: _seen.add(meal.id) && index < 5,
                animationDelay: Duration(milliseconds: index.clamp(0, 10) * 35),
                initiallyExpanded: _expanded.contains(meal.id),
                onExpansionChanged: (expanded) => expanded
                    ? _expanded.add(meal.id)
                    : _expanded.remove(meal.id),
              ),
            );
          },
        ),
      ),
    );
  }
}
