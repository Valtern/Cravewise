import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/section_heading.dart';
import '../providers/pantry_provider.dart';
import '../widgets/pantry_browser.dart';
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
    final selectedChips = SelectedPantryChips(
      selected: selected.take(8).toSet(),
      catalog: catalogAsync.valueOrNull ?? const [],
      onDeleted: ref.read(pantryProvider.notifier).remove,
    );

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
            hintText: 'Search ingredients or native names',
            suffixIcon: _query.isNotEmpty
                ? IconButton(
                    icon: const Icon(Icons.clear, size: 18),
                    tooltip: 'Clear ingredient search',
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
        if (AppMotion.reduced(context))
          selectedChips
        else
          AnimatedSize(
            duration: AppMotion.duration(context, 250),
            curve: Curves.easeInOut,
            child: selectedChips,
          ),
        if (selected.length > 8)
          Text(
            'Use Selected below to view all ${selected.length} ingredients.',
          ),
        const SizedBox(height: 16),
        const SectionHeading(title: 'Find ingredients'),
        const Text(
          'Choose the form you have. Related forms are separate ingredients.',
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
            data: (catalog) => PantryBrowser(
              catalog: catalog,
              selected: selected,
              query: _query,
              onToggle: ref.read(pantryProvider.notifier).toggle,
            ),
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
