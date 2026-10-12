import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../../../shared/widgets/scroll_index_list.dart';
import '../providers/pantry_provider.dart';
import '../widgets/ingredient_tile.dart';
import '../widgets/selected_pantry_chips.dart';

class PantryPage extends ConsumerStatefulWidget {
  const PantryPage({super.key});

  @override
  ConsumerState<PantryPage> createState() => _PantryPageState();
}

class _PantryPageState extends ConsumerState<PantryPage> {
  String _query = '';
  final TextEditingController _searchController = TextEditingController();

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final catalogAsync = ref.watch(pantryCatalogProvider);
    final selected = ref.watch(pantryProvider);

    return AppScaffold(
      currentRoute: AppRoutes.pantry,
      eyebrow: 'Step 01 / Pantry',
      title: 'Your ingredients',
      subtitle: 'Choose what you already have. You can change this anytime.',
      children: [
        TextField(
          controller: _searchController,
          decoration: InputDecoration(
            prefixIcon: const Icon(Icons.search),
            hintText: 'Search ingredients (e.g., rice, egg, spinach)',
            suffixIcon: _query.isNotEmpty
                ? IconButton(
                    icon: const Icon(Icons.clear, size: 18),
                    onPressed: () {
                      _searchController.clear();
                      setState(() => _query = '');
                    },
                  )
                : null,
          ),
          onChanged: (value) => setState(() => _query = value.trim()),
        ),
        const SizedBox(height: 16),
        SectionHeading(
          title: 'On your shelf',
          trailing: '${selected.length} selected',
        ),
        const SizedBox(height: 6),
        AnimatedSize(
          duration: AppMotion.duration(context, 250),
          curve: Curves.easeInOut,
          child: SelectedPantryChips(
            selected: selected,
            catalog: catalogAsync.valueOrNull ?? const [],
            onDeleted: ref.read(pantryProvider.notifier).remove,
          ),
        ),
        const SizedBox(height: 16),
        const SectionHeading(title: 'Canonical ingredients'),
        const Text(
          'Related forms have different preparation and amounts. Select the specific ingredient you have; related forms do not count as matches.',
        ),
        const SizedBox(height: 12),
        AnimatedSwitcher(
          duration: AppMotion.duration(context, 250),
          child: catalogAsync.when(
            loading: () => const AppPanel(
              key: ValueKey('pantry_loading'),
              child: Padding(
                padding: EdgeInsets.symmetric(vertical: 28),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      SizedBox(
                        width: 24,
                        height: 24,
                        child: CircularProgressIndicator(strokeWidth: 2.5),
                      ),
                      SizedBox(height: 12),
                      Text('Loading pantry catalog...'),
                    ],
                  ),
                ),
              ),
            ),
            error: (error, _) => AppPanel(
              key: ValueKey('pantry_error'),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.error_outline, color: AppPalette.amber),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          'Could not load ingredients.',
                          style: Theme.of(context).textTheme.titleMedium,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 8),
                  Text(
                    error.toString(),
                    style: Theme.of(context).textTheme.bodyMedium,
                  ),
                  const SizedBox(height: 14),
                  OutlinedButton.icon(
                    onPressed: () => ref.refresh(pantryCatalogProvider),
                    icon: const Icon(Icons.refresh, size: 18),
                    label: const Text('Retry loading catalog'),
                  ),
                ],
              ),
            ),
            data: (catalog) {
              final queryLower = _query.toLowerCase();
              final matches = catalog
                  .where(
                    (item) =>
                        item.name.toLowerCase().contains(queryLower) ||
                        item.displayName.toLowerCase().contains(queryLower),
                  )
                  .toList();

              return AppPanel(
                key: ValueKey('pantry_data_${matches.length}'),
                padding: const EdgeInsets.symmetric(
                  horizontal: 10,
                  vertical: 0,
                ),
                child: matches.isEmpty
                    ? Padding(
                        padding: const EdgeInsets.symmetric(vertical: 24),
                        child: Center(
                          child: Text(
                            'No ingredients match "$_query".',
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                        ),
                      )
                    : ScrollIndexList(
                        key: ValueKey(queryLower),
                        pageSize: 15,
                        maxHeight: (MediaQuery.sizeOf(context).height * 0.34)
                            .clamp(200, 400),
                        children: [
                          for (var index = 0; index < matches.length; index++)
                            Column(
                              children: [
                                IngredientTile(
                                  key: ValueKey(
                                    'ingredient_${matches[index].name}',
                                  ),
                                  ingredient: matches[index],
                                  selected: selected.contains(
                                    matches[index].name,
                                  ),
                                  onTap: () => ref
                                      .read(pantryProvider.notifier)
                                      .toggle(matches[index].name),
                                ),
                                if (index < matches.length - 1)
                                  const Divider(height: 1),
                              ],
                            ),
                        ],
                      ),
              );
            },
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
          'Your setup is saved to your account after changes.',
          style: Theme.of(
            context,
          ).textTheme.bodyMedium?.copyWith(color: AppPalette.muted),
        ),
      ],
    );
  }
}
