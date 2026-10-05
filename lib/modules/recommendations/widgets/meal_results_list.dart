import 'package:flutter/material.dart';

import '../../../shared/theme/app_motion.dart';
import '../../../shared/widgets/index_navigation.dart';
import '../models/recommendation_response.dart';
import 'meal_card.dart';

/// Only visible cards and Flutter's small scroll buffer are mounted.
/// A shortcut anchors two lazy slivers at the requested index, so variable
/// heights never require building or measuring all preceding cards.
class MealResultsList extends StatefulWidget {
  const MealResultsList({super.key, required this.meals, required this.height});

  final List<MealRecommendation> meals;
  final double height;

  @override
  State<MealResultsList> createState() => _MealResultsListState();
}

class _MealResultsListState extends State<MealResultsList> {
  static const _pageSize = 5;
  static const _center = ValueKey('meal_list_center');
  final _controller = ScrollController(keepScrollOffset: false);
  final _mountedKeys = <int, GlobalKey>{};
  final _expanded = <int>{};
  final _seen = <int>{};
  int _anchor = 0;
  int _page = 1;
  bool _pageQueued = false;

  int get _pageCount => (widget.meals.length / _pageSize).ceil();

  @override
  void initState() {
    super.initState();
    _controller.addListener(_queuePage);
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  void _queuePage() {
    if (_pageQueued) return;
    _pageQueued = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _pageQueued = false;
      if (!mounted) return;
      _mountedKeys.removeWhere((_, key) => key.currentContext == null);
      final viewport = context.findRenderObject() as RenderBox?;
      if (viewport == null || !viewport.hasSize) return;
      final top = viewport.localToGlobal(Offset.zero).dy;
      int? first;
      for (final entry in _mountedKeys.entries) {
        final box =
            entry.value.currentContext?.findRenderObject() as RenderBox?;
        if (box == null || !box.hasSize) continue;
        if (box.localToGlobal(Offset.zero).dy + box.size.height > top + 1) {
          if (first == null || entry.key < first) first = entry.key;
        }
      }
      final page = (first ?? _anchor) ~/ _pageSize + 1;
      if (page != _page) setState(() => _page = page);
    });
  }

  void _jump(int page) {
    final target = (page - 1) * _pageSize;
    if (target == _anchor) {
      _controller.animateTo(
        0,
        duration: AppMotion.duration(context, 320),
        curve: Curves.easeInOutCubic,
      );
      return;
    }
    setState(() {
      _anchor = target;
      _page = page;
      _mountedKeys.clear();
    });
    // The keyed viewport below creates a new scroll position at this anchor.
    // Other groups remain accessible by scrolling in either direction.
    _queuePage();
  }

  Widget _card(int index) {
    final meal = widget.meals[index];
    final key = _mountedKeys.putIfAbsent(index, GlobalKey.new);
    final firstAppearance = _seen.add(meal.id);
    return Padding(
      key: key,
      padding: const EdgeInsets.only(bottom: 8),
      child: MealCard(
        key: ValueKey(meal.id),
        meal: meal,
        number: index + 1,
        animateEntrance: firstAppearance && index < _pageSize,
        animationDelay: Duration(milliseconds: index.clamp(0, 10) * 35),
        initiallyExpanded: _expanded.contains(meal.id),
        onExpansionChanged: (expanded) {
          expanded ? _expanded.add(meal.id) : _expanded.remove(meal.id);
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    _queuePage();
    return Column(
      children: [
        ConstrainedBox(
          constraints: BoxConstraints(maxHeight: widget.height),
          child: KeyedSubtree(
            key: ValueKey(_anchor),
            child: Scrollbar(
              controller: _controller,
              child: CustomScrollView(
                key: const ValueKey('indexed_scroll'),
                controller: _controller,
                primary: false,
                // Small responses keep the original compact panel height.
                // Large responses always use a bounded, lazy viewport.
                shrinkWrap: widget.meals.length <= _pageSize,
                center: widget.meals.length <= _pageSize ? null : _center,
                semanticChildCount: widget.meals.length,
                slivers: [
                  SliverList(
                    delegate: SliverChildBuilderDelegate(
                      (_, index) => IndexedSemantics(
                        index: _anchor - index - 1,
                        child: _card(_anchor - index - 1),
                      ),
                      childCount: _anchor,
                      addSemanticIndexes: false,
                    ),
                  ),
                  SliverList(
                    key: _center,
                    delegate: SliverChildBuilderDelegate(
                      (_, index) => IndexedSemantics(
                        index: _anchor + index,
                        child: _card(_anchor + index),
                      ),
                      childCount: widget.meals.length - _anchor,
                      addSemanticIndexes: false,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        IndexNavigation(
          page: _page,
          pageCount: _pageCount,
          onPageSelected: _jump,
        ),
      ],
    );
  }
}
