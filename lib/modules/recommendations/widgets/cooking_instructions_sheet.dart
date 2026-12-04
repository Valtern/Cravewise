import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart' show ScrollCacheExtent;
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../assistant/widgets/recipe_assistant.dart';
import '../models/recommendation_response.dart';
import '../models/cooking_instructions.dart';
import '../services/tutorial_links.dart';
import 'cooking_instruction_block.dart';
import 'pantry_adaptations.dart';

class CookingInstructionsSheet extends ConsumerStatefulWidget {
  const CookingInstructionsSheet({super.key, required this.meal});

  final MealRecommendation meal;

  static Future<void> show(BuildContext context, MealRecommendation meal) {
    return showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      useRootNavigator: true,
      sheetAnimationStyle: MediaQuery.disableAnimationsOf(context)
          ? AnimationStyle.noAnimation
          : null,
      backgroundColor: AppPalette.parchment,
      clipBehavior: Clip.antiAlias,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
      ),
      builder: (_) => CookingInstructionsSheet(meal: meal),
    );
  }

  @override
  ConsumerState<CookingInstructionsSheet> createState() =>
      _CookingInstructionsSheetState();
}

class _CookingInstructionsSheetState
    extends ConsumerState<CookingInstructionsSheet> {
  bool _opening = false;
  String _openingLabel = 'YouTube';
  String? _launchError;
  late List<InstructionBlock> _instructions;

  @override
  void initState() {
    super.initState();
    _instructions = formatCookingInstructions(widget.meal.instructions);
  }

  @override
  void didUpdateWidget(CookingInstructionsSheet oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.meal.instructions != widget.meal.instructions) {
      _instructions = formatCookingInstructions(widget.meal.instructions);
    }
  }

  Future<void> _openExternal(Uri uri, String label) async {
    setState(() {
      _opening = true;
      _openingLabel = label;
      _launchError = null;
    });
    var opened = false;
    try {
      opened = await ref.read(tutorialLauncherProvider)(uri);
    } catch (_) {
      // Missing handlers and platform failures are recoverable in this view.
    }
    if (!mounted) return;
    setState(() {
      _opening = false;
      if (!opened) _launchError = 'Could not open $label. Please try again.';
    });
  }

  Future<void> _openAssistant() => showModalBottomSheet<void>(
    context: context,
    useRootNavigator: true,
    useSafeArea: true,
    isScrollControlled: true,
    backgroundColor: AppPalette.parchment,
    clipBehavior: Clip.antiAlias,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(16)),
    ),
    builder: (context) {
      final media = MediaQuery.of(context);
      return Padding(
        padding: EdgeInsets.only(bottom: media.viewInsets.bottom),
        child: SizedBox(
          height:
              (media.size.height -
                  media.viewInsets.bottom -
                  media.padding.top) *
              0.9,
          child: GrainBackground(
            child: SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(18, 8, 18, 12),
                child: RecipeAssistant(meal: widget.meal),
              ),
            ),
          ),
        ),
      );
    },
  );

  Future<void> _openTutorial() =>
      _openExternal(youtubeSearchUri(widget.meal.name), 'YouTube');

  Widget _evidenceLink(String url, String label) {
    final uri = catalogEvidenceUri(url);
    if (uri == null) return const SizedBox.shrink();
    return TextButton.icon(
      onPressed: _opening ? null : () => _openExternal(uri, label),
      icon: const Icon(Icons.open_in_new, size: 16),
      label: Text(label),
    );
  }

  List<Widget> _sourceLinks(RecipeAttribution attribution) {
    final seen = <String>{};
    return [
      for (final (url, label) in [
        (attribution.sourceUrl, 'Source recipe'),
        if (attribution.additionalSourceUrl != null)
          (attribution.additionalSourceUrl!, 'Original recipe source'),
        (attribution.revisionUrl, 'Reviewed revision'),
        (
          attribution.historyUrl,
          attribution.source == 'wikibooks'
              ? 'Contributor history'
              : 'Source publication',
        ),
        (
          attribution.licenseUrl,
          attribution.source == 'wikibooks'
              ? 'CC BY-SA license'
              : 'Source rights',
        ),
      ])
        if (seen.add(url)) _evidenceLink(url, label),
    ];
  }

  @override
  Widget build(BuildContext context) {
    final meal = widget.meal;
    final attribution = meal.attribution;
    final method = _instructions
        .where((b) => b.kind != InstructionKind.source)
        .toList();
    final credits = <String>{
      ..._instructions
          .where((b) => b.kind == InstructionKind.source)
          .map((b) => b.text),
    }.toList();
    void credit(String value, [String prefix = '']) {
      if (value.isNotEmpty && !credits.any((text) => text.contains(value))) {
        credits.add('$prefix$value');
      }
    }

    if (attribution != null) {
      credit(attribution.pageTitle);
      credit(attribution.credit, 'Credit: ');
      credit(attribution.additionalCredit);
      credit(
        attribution.licenseName,
        '${attribution.source == 'wikibooks' ? 'License' : 'Content basis'}: ',
      );
      credit(attribution.revisionId, 'Reviewed revision: ');
      credit(attribution.changes, 'Adapted for CraveWise: ');
    }
    final textTheme = Theme.of(context).textTheme;
    return SelectionArea(
      child: DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.85,
        minChildSize: 0.45,
        maxChildSize: 0.95,
        builder: (context, scroll) => GrainBackground(
          child: ListView(
            controller: scroll,
            scrollCacheExtent: const ScrollCacheExtent.pixels(0),
            padding: EdgeInsets.fromLTRB(
              18,
              8,
              18,
              28 + MediaQuery.viewInsetsOf(context).bottom,
            ),
            // Keep long instructions and source evidence outside initial layout
            // until they enter the sheet's viewport.
            children: [
              Center(
                child: Container(
                  width: 40,
                  height: 4,
                  decoration: BoxDecoration(
                    color: AppPalette.line,
                    borderRadius: BorderRadius.circular(3),
                  ),
                ),
              ),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Cooking Instructions',
                      style: textTheme.titleLarge,
                    ),
                  ),
                  IconButton(
                    tooltip: 'Close cooking instructions',
                    onPressed: () => Navigator.pop(context),
                    icon: const Icon(Icons.close),
                  ),
                ],
              ),
              const SizedBox(height: 12),
              Text(meal.name, style: textTheme.headlineMedium),
              const SizedBox(height: 8),
              Text(
                '${meal.timingLabel}${attribution == null || meal.prepMinutes == null ? '' : ' preparation'} · ${meal.servingsLabel} · ${meal.costLabel}',
              ),
              if (meal.incompletePrice) ...[
                const SizedBox(height: 8),
                const Text('Check the full ingredient cost before shopping.'),
              ],
              if (meal.description.isNotEmpty) ...[
                const SizedBox(height: 8),
                Text(meal.description),
              ],
              if (meal.costIsApproximate) ...[
                const SizedBox(height: 8),
                const Text(
                  'Approximate portion costs use modeled prices or quantities. Check the recipe amounts before buying; full pack checkout costs can differ.',
                ),
              ],
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: _openAssistant,
                icon: const Icon(Icons.chat_bubble_outline),
                label: const Text('Ask Tony (experimental)'),
              ),
              const SizedBox(height: 20),
              Text('Ingredients', style: textTheme.titleMedium),
              const SizedBox(height: 8),
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: AppPanel(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('From your pantry', style: textTheme.labelLarge),
                          const SizedBox(height: 8),
                          if (meal.coveredIngredients.isEmpty)
                            const Text('None yet'),
                          for (final item in meal.coveredIngredients)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: _IngredientLine(
                                icon: Icons.check_box,
                                name: item.displayName,
                                detail: item.amountLabel,
                                relatedForms: item.relatedForms,
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: AppPanel(
                      padding: const EdgeInsets.all(10),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('To pick up', style: textTheme.labelLarge),
                          const SizedBox(height: 8),
                          if (meal.missingIngredients.isEmpty)
                            const Text('Nothing to purchase'),
                          for (final item in meal.missingIngredients)
                            Padding(
                              padding: const EdgeInsets.only(bottom: 6),
                              child: _IngredientLine(
                                icon: Icons.check_box_outline_blank,
                                name: item.displayName,
                                relatedForms: item.relatedForms,
                                detail: meal.incompletePrice
                                    ? item.amountLabel
                                    : '${item.amountLabel} · ${item.formattedCost}',
                                evidenceLabel: [
                                  item.pricing?.label,
                                  item.quantityEstimateLabel,
                                ].whereType<String>().join(' · '),
                              ),
                            ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              for (final item in meal.missingIngredients)
                if (item.pricing?.conversion case final conversion?)
                  Padding(
                    padding: const EdgeInsets.only(top: 12),
                    child: AppPanel(
                      padding: const EdgeInsets.all(12),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            '${item.displayName} estimate',
                            style: textTheme.labelLarge,
                          ),
                          if (conversion['grams_per_target_unit'] != null &&
                              item.name == 'egg')
                            Text(
                              'Uses a ${conversion['grams_per_target_unit']} g whole egg standard.',
                            ),
                          if (conversion['limitations'] is String)
                            Text(conversion['limitations'] as String),
                          if (conversion['factor_source'] is String)
                            Text(
                              conversion['factor_source'] as String,
                              style: textTheme.bodySmall,
                            ),
                          if (conversion['factor_url'] is String)
                            _evidenceLink(
                              conversion['factor_url'] as String,
                              'Conversion evidence',
                            ),
                        ],
                      ),
                    ),
                  ),
              if (!meal.incompletePrice)
                PantryAdaptations(
                  missingNames: meal.missingIngredients
                      .map((item) => item.name)
                      .toSet(),
                ),
              const SizedBox(height: 18),
              Text('Instructions', style: textTheme.titleMedium),
              const SizedBox(height: 8),
              if (method.isEmpty)
                const SelectableText(
                  'Instructions are not available for this recipe yet.',
                ),
              for (var i = 0; i < method.length; i++)
                CookingInstructionBlock(
                  key: ValueKey('cooking_block_$i'),
                  block: method[i],
                ),
              if (credits.isNotEmpty || attribution != null) ...[
                const SizedBox(height: 20),
                Material(
                  color: Colors.transparent,
                  child: ExpansionTile(
                    key: PageStorageKey('source_credits_${meal.id}'),
                    tilePadding: EdgeInsets.zero,
                    title: Text(
                      'Source and credits',
                      style: textTheme.titleMedium,
                    ),
                    expandedCrossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      for (final notice in credits)
                        Padding(
                          padding: const EdgeInsets.only(bottom: 6),
                          child: Text(notice),
                        ),
                      if (attribution != null)
                        Wrap(spacing: 8, children: _sourceLinks(attribution)),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 24),
              FilledButton.icon(
                onPressed: _opening ? null : _openTutorial,
                icon: const Icon(Icons.open_in_new, size: 18),
                label: Text(
                  _opening
                      ? 'Opening $_openingLabel…'
                      : 'Search tutorials on YouTube',
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Searches by recipe name. Videos are not curated by CraveWise.',
                style: textTheme.bodySmall,
              ),
              AnimatedSize(
                duration: AppMotion.duration(context, 180),
                child: _launchError == null
                    ? const SizedBox.shrink()
                    : Padding(
                        padding: const EdgeInsets.only(top: 12),
                        child: Text(
                          _launchError!,
                          style: const TextStyle(color: AppPalette.olive),
                        ),
                      ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _IngredientLine extends StatelessWidget {
  const _IngredientLine({
    required this.icon,
    required this.name,
    required this.detail,
    this.evidenceLabel,
    this.relatedForms = const [],
  });
  final IconData icon;
  final String name;
  final String detail;
  final String? evidenceLabel;
  final List<String> relatedForms;
  @override
  Widget build(BuildContext context) => Row(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Icon(icon, size: 14, color: AppPalette.olive),
      const SizedBox(width: 5),
      Expanded(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              name,
              style: Theme.of(
                context,
              ).textTheme.bodyMedium?.copyWith(color: AppPalette.charcoal),
            ),
            Text(
              detail,
              style: Theme.of(
                context,
              ).textTheme.bodySmall?.copyWith(color: AppPalette.muted),
            ),
            if (evidenceLabel != null)
              Text(
                evidenceLabel!,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            if (relatedForms.isNotEmpty)
              Text(
                'Related forms: ${relatedForms.join(', ')}. Preparation and amounts differ; these do not count as pantry matches.',
                style: Theme.of(context).textTheme.bodySmall,
              ),
          ],
        ),
      ),
    ],
  );
}
