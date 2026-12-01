import 'package:flutter/material.dart';

import '../../../shared/widgets/app_panel.dart';
import '../models/pantry_ingredient.dart';
import 'ingredient_tile.dart';

/// Browse metadata only. Every selection returns the unchanged canonical name.
class PantryBrowser extends StatefulWidget {
  const PantryBrowser({
    super.key,
    required this.catalog,
    required this.selected,
    required this.query,
    required this.onToggle,
  });

  final List<PantryIngredient> catalog;
  final Set<String> selected;
  final String query;
  final ValueChanged<String> onToggle;

  @override
  State<PantryBrowser> createState() => _PantryBrowserState();
}

class _PantryBrowserState extends State<PantryBrowser> {
  String _category = 'all';
  String _view = 'common';
  final _scroll = ScrollController();

  @override
  void dispose() {
    _scroll.dispose();
    super.dispose();
  }

  void _resetScroll() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && _scroll.hasClients) _scroll.jumpTo(0);
    });
  }

  @override
  void didUpdateWidget(PantryBrowser oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.query != widget.query) _resetScroll();
  }

  @override
  Widget build(BuildContext context) {
    final searching = widget.query.trim().isNotEmpty;
    final categories = widget.catalog.map((i) => i.category).toSet().toList()
      ..sort();
    final category = categories.contains(_category) ? _category : 'all';
    var matches = widget.catalog.where((item) {
      if (searching) return item.matches(widget.query);
      if (category != 'all' && item.category != category) return false;
      return _view != 'selected' || widget.selected.contains(item.name);
    }).toList();
    matches.sort((a, b) {
      if (searching) {
        final rank = a
            .searchRank(widget.query)
            .compareTo(b.searchRank(widget.query));
        if (rank != 0) return rank;
      }
      if (!searching && _view == 'common') {
        final staple = (a.commonRank ?? 10000).compareTo(b.commonRank ?? 10000);
        if (staple != 0) return staple;
        final usage = b.recipeCount.compareTo(a.recipeCount);
        if (usage != 0) return usage;
      }
      return a.displayName.toLowerCase().compareTo(b.displayName.toLowerCase());
    });
    if (!searching && _view == 'common') matches = matches.take(24).toList();
    final shortList = matches.length <= 5;
    final maxListHeight = (MediaQuery.sizeOf(context).height * 0.42)
        .clamp(220, 420)
        .toDouble();
    final list = Scrollbar(
      controller: _scroll,
      thumbVisibility: true,
      child: ListView.separated(
        key: const ValueKey('pantry_ingredient_list'),
        controller: _scroll,
        primary: false,
        shrinkWrap: shortList,
        itemCount: matches.length,
        separatorBuilder: (_, _) => const Divider(height: 1),
        itemBuilder: (context, index) {
          final item = matches[index];
          return IngredientTile(
            key: ValueKey('ingredient_${item.name}'),
            ingredient: item,
            selected: widget.selected.contains(item.name),
            onTap: () => widget.onToggle(item.name),
          );
        },
      ),
    );

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!searching) ...[
          DropdownButtonFormField<String>(
            key: ValueKey('category_$category'),
            initialValue: category,
            isExpanded: true,
            decoration: const InputDecoration(labelText: 'Browse a category'),
            items: [
              const DropdownMenuItem(
                value: 'all',
                child: Text('All categories'),
              ),
              for (final name in categories)
                DropdownMenuItem(
                  value: name,
                  child: Text(
                    name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
            ],
            onChanged: (value) {
              setState(() {
                _category = value ?? 'all';
                _view = 'all';
              });
              _resetScroll();
            },
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 4,
            children: [
              for (final entry in {
                'common': 'Common',
                'all': 'All ingredients',
                'selected': 'Selected (${widget.selected.length})',
              }.entries)
                FilterChip(
                  key: ValueKey('pantry_view_${entry.key}'),
                  label: Text(entry.value),
                  selected: _view == entry.key,
                  onSelected: (_) {
                    setState(() {
                      _view = entry.key;
                      _category = 'all';
                    });
                    _resetScroll();
                  },
                ),
            ],
          ),
          const SizedBox(height: 6),
        ],
        Semantics(
          liveRegion: true,
          child: Text(
            searching
                ? '${matches.length} ${matches.length == 1 ? 'result' : 'results'} across all categories'
                : '${matches.length} shown · ${widget.catalog.length} ingredients available',
          ),
        ),
        const SizedBox(height: 8),
        AppPanel(
          padding: const EdgeInsets.symmetric(horizontal: 10),
          child: matches.isEmpty
              ? Padding(
                  padding: const EdgeInsets.symmetric(vertical: 24),
                  child: Text(
                    searching
                        ? 'No ingredients match "${widget.query}". Try another name.'
                        : 'No ingredients in this view. Choose All ingredients or another category.',
                  ),
                )
              : shortList
              ? ConstrainedBox(
                  constraints: BoxConstraints(maxHeight: maxListHeight),
                  child: list,
                )
              : SizedBox(height: maxListHeight, child: list),
        ),
      ],
    );
  }
}
