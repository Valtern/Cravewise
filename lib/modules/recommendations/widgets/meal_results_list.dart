import 'package:flutter/material.dart';

import '../models/recommendation_response.dart';
import 'meal_card.dart';

/// One bounded lazy viewport. Appending API pages preserves its scroll position.
class MealResultsList extends StatefulWidget {
  const MealResultsList({
    super.key,
    required this.meals,
    required this.height,
    this.onLoadMore,
    this.loadingMore = false,
    this.footer,
  });

  final List<MealRecommendation> meals;
  final double height;
  final VoidCallback? onLoadMore;
  final bool loadingMore;
  final Widget? footer;

  @override
  State<MealResultsList> createState() => _MealResultsListState();
}

class _MealResultsListState extends State<MealResultsList> {
  final _controller = ScrollController(keepScrollOffset: false);
  final _expanded = <int>{};
  final _seen = <int>{};
  bool _queued = false;

  @override
  void initState() {
    super.initState();
    _controller.addListener(_loadNearEnd);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _loadNearEnd() {
    if (_queued || widget.onLoadMore == null || widget.loadingMore) return;
    _queued = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _queued = false;
      if (!mounted || !_controller.hasClients || widget.loadingMore) return;
      if (_controller.position.extentAfter < 500) widget.onLoadMore?.call();
    });
  }

  @override
  Widget build(BuildContext context) {
    _loadNearEnd();
    return ConstrainedBox(
      constraints: BoxConstraints(maxHeight: widget.height),
      child: Scrollbar(
        controller: _controller,
        child: ListView.builder(
          key: const ValueKey('meal_scroll'),
          controller: _controller,
          primary: false,
          shrinkWrap: widget.meals.length <= 5,
          itemCount: widget.meals.length + 1,
          itemBuilder: (_, index) {
            if (index == widget.meals.length) {
              return widget.loadingMore
                  ? const Padding(
                      padding: EdgeInsets.all(16),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  : widget.footer ?? const SizedBox.shrink();
            }
            final meal = widget.meals[index];
            return Padding(
              padding: const EdgeInsets.only(bottom: 8),
              child: MealCard(
                key: ValueKey(meal.id),
                meal: meal,
                number: index + 1,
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
