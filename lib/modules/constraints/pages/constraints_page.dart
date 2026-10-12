import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../providers/constraints_provider.dart';

class ConstraintsPage extends ConsumerWidget {
  const ConstraintsPage({super.key});
  static const _budgetPresets = <int?>[null, 0, 100, 300, 500, 1000];
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final constraints = ref.watch(constraintsProvider);
    return AppScaffold(
      currentRoute: AppRoutes.constraints,
      eyebrow: 'Step 02 / Your needs',
      title: 'Set your preferences',
      subtitle: 'Tell us your budget and any food restrictions.',
      children: [
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Meal budget',
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                        const SizedBox(height: 3),
                        Text(
                          constraints.budget == null
                              ? 'Spending does not filter recipes'
                              : constraints.budget == 0
                              ? 'Zero estimated additional spending'
                              : 'Maximum additional purchase cost (NT\$)',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  AnimatedSwitcher(
                    duration: AppMotion.duration(context, 200),
                    child: Text(
                      constraints.budget == null
                          ? 'No limit'
                          : 'NT\$${constraints.budget}',
                      key: ValueKey(constraints.budget),
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                  ),
                ],
              ),
              SliderTheme(
                data: SliderTheme.of(context).copyWith(
                  activeTrackColor: AppPalette.gold,
                  inactiveTrackColor: AppPalette.line,
                  thumbColor: AppPalette.gold,
                  trackHeight: 4,
                ),
                child: Slider(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 24,
                    vertical: 14,
                  ),
                  value: (constraints.budget ?? 100).toDouble(),
                  min: 0,
                  max: 1000,
                  divisions: 100,
                  label: constraints.budget == null
                      ? 'Select a limit'
                      : 'NT\$${constraints.budget}',
                  onChanged: (value) => ref
                      .read(constraintsProvider.notifier)
                      .setBudget(value.round()),
                ),
              ),
              Transform.translate(
                offset: const Offset(0, -6),
                child: const Padding(
                  padding: EdgeInsets.symmetric(horizontal: 24),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('0', style: TextStyle(fontSize: 11)),
                      Text('1,000', style: TextStyle(fontSize: 11)),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 10),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  for (final preset in _budgetPresets)
                    SizedBox(
                      width: 84,
                      child: ChoiceChip(
                        showCheckmark: false,
                        shape: RoundedRectangleBorder(
                          borderRadius: BorderRadius.circular(5),
                        ),
                        label: Text(
                          preset == null ? 'No limit' : 'NT\$$preset',
                          style: const TextStyle(fontSize: 10),
                        ),
                        selected: constraints.budget == preset,
                        onSelected: (_) {
                          final controller = ref.read(
                            constraintsProvider.notifier,
                          );
                          preset == null
                              ? controller.setNoLimit()
                              : controller.setBudget(preset);
                        },
                      ),
                    ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 10),
        AppPanel(
          child: Material(
            color: Colors.transparent,
            child: SwitchListTile.adaptive(
              contentPadding: EdgeInsets.zero,
              title: const Text('Cook with what I have'),
              subtitle: const Text(
                'Requires every required ingredient, including water and seasonings. Optional ingredients can be skipped. Check that you have enough of each.',
              ),
              value: constraints.cookNow,
              onChanged: ref.read(constraintsProvider.notifier).setCookNow,
            ),
          ),
        ),
        const SizedBox(height: 10),
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                'Food restrictions',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 4),
              const Text('Exclude ingredients or select common restrictions.'),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(
                key: ValueKey(constraints.restrictions.join(',')),
                isExpanded: true,
                decoration: const InputDecoration(
                  hintText: 'Add a restriction',
                ),
                items: [
                  for (final option in supportedRestrictions.where(
                    (e) => !constraints.restrictions.contains(e.canonicalKey),
                  ))
                    DropdownMenuItem(
                      value: option.canonicalKey,
                      child: Text(option.label),
                    ),
                ],
                onChanged: (value) {
                  if (value != null) {
                    ref
                        .read(constraintsProvider.notifier)
                        .toggleRestriction(value);
                  }
                },
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  for (final option in supportedRestrictions.where(
                    (e) => constraints.restrictions.contains(e.canonicalKey),
                  ))
                    InputChip(
                      key: ValueKey('restriction_${option.canonicalKey}'),
                      label: Text(option.label),
                      deleteIcon: const Icon(Icons.close, size: 14),
                      onDeleted: () => ref
                          .read(constraintsProvider.notifier)
                          .toggleRestriction(option.canonicalKey),
                    ),
                ],
              ),
            ],
          ),
        ),
        const SizedBox(height: 16),
        FilledButton.icon(
          style: FilledButton.styleFrom(
            backgroundColor: AppPalette.olive,
            foregroundColor: AppPalette.paper,
          ),
          onPressed: () =>
              Navigator.pushNamed(context, AppRoutes.recommendations),
          icon: const Icon(Icons.arrow_forward, size: 18),
          label: const Text('Find meals'),
        ),
      ],
    );
  }
}
