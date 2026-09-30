import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../models/pantry_ingredient.dart';
import '../providers/pantry_provider.dart';
import '../widgets/ingredient_tile.dart';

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
      title: 'Start with your pantry.',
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
        const SizedBox(height: 27),
        SectionHeading(
          title: 'On your shelf',
          trailing: '${selected.length} selected',
        ),
        const SizedBox(height: 12),
        AnimatedSize(
          duration: const Duration(milliseconds: 250),
          curve: Curves.easeInOut,
          child: AppPanel(
            child: selected.isEmpty
                ? Text(
                    'Your pantry is empty. Tap ingredients below to add what you have.',
                    style: Theme.of(context).textTheme.bodyMedium,
                  )
                : Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    children: selected.map((canonicalName) {
                      final item = catalogAsync.valueOrNull?.firstWhere(
                        (i) => i.name == canonicalName,
                        orElse: () => PantryIngredient(id: 0, name: canonicalName),
                      );
                      final label = item?.displayName ?? canonicalName;
                      return InputChip(
                        key: ValueKey('chip_$canonicalName'),
                        label: Text(label),
                        deleteIcon: const Icon(Icons.close, size: 16),
                        onDeleted: () =>
                            ref.read(pantryProvider.notifier).remove(canonicalName),
                        deleteIconColor: AppPalette.charcoal,
                      );
                    }).toList(),
                  ),
          ),
        ),
        const SizedBox(height: 28),
        const SectionHeading(title: 'Canonical ingredients'),
        const SizedBox(height: 12),
        AnimatedSwitcher(
          duration: const Duration(milliseconds: 250),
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
                  .where((item) =>
                      item.name.toLowerCase().contains(queryLower) ||
                      item.displayName.toLowerCase().contains(queryLower))
                  .toList();

              return AppPanel(
                key: ValueKey('pantry_data_${matches.length}'),
                padding:
                    const EdgeInsets.symmetric(horizontal: 18, vertical: 6),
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
                    : Column(
                        children: [
                          for (var index = 0; index < matches.length; index++) ...[
                            IngredientTile(
                              ingredient: matches[index],
                              selected: selected.contains(matches[index].name),
                              onTap: () => ref
                                  .read(pantryProvider.notifier)
                                  .toggle(matches[index].name),
                            ),
                            if (index < matches.length - 1)
                              const Divider(height: 1),
                          ],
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
          'Your selection stays in memory while navigating the app.',
          style: Theme.of(context)
              .textTheme
              .bodyMedium
              ?.copyWith(color: AppPalette.muted),
        ),
      ],
    );
  }
}
