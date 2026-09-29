import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../providers/pantry_provider.dart';
import '../widgets/ingredient_tile.dart';

class PantryPage extends ConsumerStatefulWidget {
  const PantryPage({super.key});

  @override
  ConsumerState<PantryPage> createState() => _PantryPageState();
}

class _PantryPageState extends ConsumerState<PantryPage> {
  String query = '';

  @override
  Widget build(BuildContext context) {
    final catalog = ref.watch(pantryCatalogProvider);
    final selected = ref.watch(pantryProvider);
    final matches = catalog
        .where((item) => item.name.toLowerCase().contains(query.toLowerCase()))
        .toList();

    return AppScaffold(
      currentRoute: AppRoutes.pantry,
      eyebrow: 'Step 01 / Pantry',
      title: 'Start with your pantry.',
      subtitle: 'Choose what you already have. You can change this anytime.',
      children: [
        TextField(
          decoration: const InputDecoration(
            prefixIcon: Icon(Icons.search),
            hintText: 'Search ingredients',
          ),
          onChanged: (value) => setState(() => query = value.trim()),
        ),
        const SizedBox(height: 27),
        SectionHeading(
          title: 'On your shelf',
          trailing: '${selected.length} selected',
        ),
        const SizedBox(height: 12),
        AppPanel(
          child: selected.isEmpty
              ? Text(
                  'Your pantry is empty. Add a few ingredients below.',
                  style: Theme.of(context).textTheme.bodyMedium,
                )
              : Wrap(
                  spacing: 8,
                  runSpacing: 4,
                  children: catalog
                      .where((item) => selected.contains(item.id))
                      .map(
                        (item) => InputChip(
                          label: Text(item.name),
                          onDeleted: () =>
                              ref.read(pantryProvider.notifier).remove(item.id),
                        ),
                      )
                      .toList(),
                ),
        ),
        const SizedBox(height: 28),
        const SectionHeading(title: 'Common ingredients'),
        const SizedBox(height: 12),
        AppPanel(
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 4),
          child: matches.isEmpty
              ? Padding(
                  padding: const EdgeInsets.symmetric(vertical: 20),
                  child: Text(
                    'No ingredients found. Try another search.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                )
              : Column(
                  children: [
                    for (var index = 0; index < matches.length; index++) ...[
                      IngredientTile(
                        ingredient: matches[index],
                        selected: selected.contains(matches[index].id),
                        onTap: () => ref
                            .read(pantryProvider.notifier)
                            .toggle(matches[index].id),
                      ),
                      if (index < matches.length - 1) const Divider(height: 1),
                    ],
                  ],
                ),
        ),
        const SizedBox(height: 28),
        FilledButton.icon(
          onPressed: () => Navigator.pushNamed(context, AppRoutes.constraints),
          icon: const Icon(Icons.arrow_forward),
          label: const Text('Set your needs'),
        ),
        const SizedBox(height: 12),
        Text(
          'Your selection stays here while the app is open.',
          style: Theme.of(
            context,
          ).textTheme.bodyMedium?.copyWith(color: AppPalette.muted),
        ),
      ],
    );
  }
}
