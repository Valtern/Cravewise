import 'dart:math' as math;

import 'package:flutter/material.dart';
import '../theme/app_motion.dart';
import 'package:flutter/rendering.dart';

import '../theme/app_theme.dart';

/// A bounded continuous list with local index shortcuts for the small catalog.
/// All children stay mounted, preserving card expansion and entrance animations.
class ScrollIndexList extends StatefulWidget {
  const ScrollIndexList({
    super.key,
    required this.children,
    required this.pageSize,
    required this.maxHeight,
    this.spacing = 0,
  });

  final List<Widget> children;
  final int pageSize;
  final double maxHeight;
  final double spacing;

  @override
  State<ScrollIndexList> createState() => _ScrollIndexListState();
}

class _ScrollIndexListState extends State<ScrollIndexList> {
  final _scroll = ScrollController();
  late List<GlobalKey> _itemKeys;
  int _page = 1;
  double _firstGroupHeight = double.infinity;
  double _lastGroupHeight = double.infinity;
  bool _measureQueued = false;

  int get _pageCount => (widget.children.length / widget.pageSize).ceil();

  @override
  void initState() {
    super.initState();
    _itemKeys = List.generate(widget.children.length, (_) => GlobalKey());
    _scroll.addListener(_updatePage);
    _queueMeasure();
  }

  @override
  void didUpdateWidget(ScrollIndexList oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.children.length != widget.children.length) {
      _itemKeys = List.generate(widget.children.length, (_) => GlobalKey());
      _page = 1;
      if (_scroll.hasClients) _scroll.jumpTo(0);
    }
    _queueMeasure();
  }

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _queueMeasure() {
    if (_measureQueued) return;
    _measureQueued = true;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _measureQueued = false;
      if (!mounted || _itemKeys.isEmpty) return;
      final boxes = _itemKeys.map(
        (key) => key.currentContext?.findRenderObject(),
      );
      if (boxes.any((box) => box is! RenderBox || !box.hasSize)) return;
      final heights = boxes
          .cast<RenderBox>()
          .map((box) => box.size.height)
          .toList();
      final first = heights.take(widget.pageSize).fold(0.0, (a, b) => a + b);
      final last = heights
          .skip((_pageCount - 1) * widget.pageSize)
          .fold(0.0, (a, b) => a + b);
      // Ignore subpixel layout rounding; it must not trigger endless relayouts.
      if ((first - _firstGroupHeight).abs() > 0.5 ||
          (last - _lastGroupHeight).abs() > 0.5) {
        setState(() {
          _firstGroupHeight = first;
          _lastGroupHeight = last;
        });
      }
      _updatePage();
    });
  }

  double _offsetFor(int index) {
    final box = _itemKeys[index].currentContext!.findRenderObject()!;
    return RenderAbstractViewport.of(box).getOffsetToReveal(box, 0).offset;
  }

  void _updatePage() {
    if (!_scroll.hasClients || _itemKeys.isEmpty) return;
    var index = 0;
    for (var i = 1; i < _itemKeys.length; i++) {
      if (_itemKeys[i].currentContext == null ||
          _offsetFor(i) > _scroll.offset + 1) {
        break;
      }
      index = i;
    }
    final page = index ~/ widget.pageSize + 1;
    if (page != _page) setState(() => _page = page);
  }

  void _jumpToPage(int page) {
    if (!_scroll.hasClients || page < 1 || page > _pageCount) return;
    final offset = _offsetFor(
      (page - 1) * widget.pageSize,
    ).clamp(0.0, _scroll.position.maxScrollExtent);
    _scroll.animateTo(
      offset,
      duration: AppMotion.duration(context, 320),
      curve: Curves.easeInOutCubic,
    );
  }

  @override
  Widget build(BuildContext context) {
    if (widget.children.isEmpty) return const SizedBox.shrink();
    final height = math.min(widget.maxHeight, _firstGroupHeight);
    return Column(
      children: [
        SizedBox(
          height: height,
          child: Scrollbar(
            controller: _scroll,
            child: SingleChildScrollView(
              key: const ValueKey('indexed_scroll'),
              controller: _scroll,
              primary: false,
              child: NotificationListener<SizeChangedLayoutNotification>(
                onNotification: (_) {
                  _queueMeasure();
                  return false;
                },
                child: SizeChangedLayoutNotifier(
                  child: Column(
                    children: [
                      for (var i = 0; i < widget.children.length; i++)
                        Padding(
                          key: _itemKeys[i],
                          padding: EdgeInsets.only(bottom: widget.spacing),
                          child: widget.children[i],
                        ),
                      // Let even the final, short group align at the viewport top.
                      SizedBox(height: math.max(0, height - _lastGroupHeight)),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Text(
          'Page $_page of $_pageCount',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        LayoutBuilder(
          builder: (context, constraints) {
            final pages = {
              1,
              _pageCount,
              _page - 1,
              _page,
              _page + 1,
            }.where((page) => page >= 1 && page <= _pageCount).toList()..sort();
            double rowWidth() {
              final gaps = List.generate(
                pages.length - 1,
                (i) => pages[i + 1] - pages[i] > 1 ? 1 : 0,
              ).fold(0, (a, b) => a + b);
              return 96 + pages.length * 48 + gaps * 24;
            }

            // Keep current/last shortcuts; drop neighbours before compact fallback.
            for (final candidate in [_page - 1, _page + 1, 1]) {
              if (rowWidth() <= constraints.maxWidth) break;
              if (candidate != _page && candidate != _pageCount) {
                pages.remove(candidate);
              }
            }
            final compact = rowWidth() > constraints.maxWidth;
            return Row(
              key: const ValueKey('index_navigation_row'),
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                IconButton(
                  tooltip: 'Previous page',
                  onPressed: _page > 1 ? () => _jumpToPage(_page - 1) : null,
                  icon: const Icon(Icons.chevron_left),
                ),
                if (compact)
                  Expanded(child: Center(child: Text('$_page / $_pageCount'))),
                if (!compact)
                  for (var i = 0; i < pages.length; i++) ...[
                    if (i > 0 && pages[i] - pages[i - 1] > 1)
                      const SizedBox(
                        width: 24,
                        child: Center(child: Text('…')),
                      ),
                    Semantics(
                      selected: pages[i] == _page,
                      child: AnimatedContainer(
                        duration: AppMotion.duration(context, 180),
                        decoration: BoxDecoration(
                          color: pages[i] == _page
                              ? AppPalette.gold
                              : Colors.transparent,
                          borderRadius: BorderRadius.circular(4),
                        ),
                        child: SizedBox(
                          width: 48,
                          height: 48,
                          child: TextButton(
                            key: ValueKey('index_page_${pages[i]}'),
                            style: TextButton.styleFrom(
                              minimumSize: const Size(48, 48),
                              padding: EdgeInsets.zero,
                            ),
                            onPressed: () => _jumpToPage(pages[i]),
                            child: Text('${pages[i]}'),
                          ),
                        ),
                      ),
                    ),
                  ],
                IconButton(
                  tooltip: 'Next page',
                  onPressed: _page < _pageCount
                      ? () => _jumpToPage(_page + 1)
                      : null,
                  icon: const Icon(Icons.chevron_right),
                ),
              ],
            );
          },
        ),
      ],
    );
  }
}
