import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';

import '../../../shared/theme/app_theme.dart';
import '../models/pantry_ingredient.dart';

/// Retains removed chips only until their exit transition finishes.
/// Pantry membership always comes from Riverpod via [selected].
class SelectedPantryChips extends StatefulWidget {
  const SelectedPantryChips({
    super.key,
    required this.selected,
    required this.catalog,
    required this.onDeleted,
  });

  final Set<String> selected;
  final List<PantryIngredient> catalog;
  final ValueChanged<String> onDeleted;

  @override
  State<SelectedPantryChips> createState() => _SelectedPantryChipsState();
}

class _SelectedPantryChipsState extends State<SelectedPantryChips> {
  late final List<String> _visibleNames = widget.selected.toList();

  @override
  void didUpdateWidget(SelectedPantryChips oldWidget) {
    super.didUpdateWidget(oldWidget);
    for (final name in widget.selected) {
      if (!_visibleNames.contains(name)) _visibleNames.add(name);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_visibleNames.isEmpty) {
      return Text(
        'Your pantry is empty. Tap ingredients below to add what you have.',
        style: Theme.of(context).textTheme.bodyMedium,
      );
    }
    return Wrap(
      spacing: 8,
      runSpacing: 6,
      children: [
        for (final name in _visibleNames)
          TweenAnimationBuilder<double>(
            key: ValueKey('chip_transition_$name'),
            tween: Tween(begin: 0, end: widget.selected.contains(name) ? 1 : 0),
            duration: AppMotion.duration(context, 180),
            curve: Curves.easeInOut,
            onEnd: () {
              if (!widget.selected.contains(name)) {
                setState(() => _visibleNames.remove(name));
              }
            },
            builder: (context, progress, child) => IgnorePointer(
              ignoring: !widget.selected.contains(name),
              child: ExcludeSemantics(
                excluding: !widget.selected.contains(name),
                child: Opacity(
                  opacity: progress,
                  child: Transform.scale(
                    scale: 0.9 + 0.1 * progress,
                    child: child,
                  ),
                ),
              ),
            ),
            child: InputChip(
              key: ValueKey('chip_$name'),
              label: Text(
                widget.catalog
                    .firstWhere(
                      (item) => item.name == name,
                      orElse: () => PantryIngredient(id: 0, name: name),
                    )
                    .displayName,
              ),
              deleteIcon: const Icon(Icons.close, size: 16),
              onDeleted: () => widget.onDeleted(name),
              deleteIconColor: AppPalette.charcoal,
            ),
          ),
      ],
    );
  }
}
