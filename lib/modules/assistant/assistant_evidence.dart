import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../auth/providers/auth_provider.dart';
import '../pantry/models/pantry_ingredient.dart';
import '../pantry/providers/pantry_provider.dart';
import '../recommendations/models/cooking_instructions.dart';
import '../recommendations/models/recommendation_response.dart';
import '../recommendations/providers/recommendations_provider.dart';
import 'culinary_references.dart';

class AssistantEvidence {
  AssistantEvidence._({
    required this.meal,
    required this.response,
    required this.sources,
    required this.recipeName,
    required bool Function() isApplied,
  }) : _isApplied = isApplied,
       scopeKey = '${++_nextScope}';

  static int _nextScope = 0;
  final Map<String, dynamic> meal;
  final Map<String, dynamic> response;
  final Map<String, String> sources;
  final String recipeName;
  final String scopeKey;
  final bool Function() _isApplied;

  final _listeners = <VoidCallback>{};
  bool _current = true;
  bool get isCurrent => _current && _isApplied() && _current;

  VoidCallback onInvalidated(VoidCallback listener) {
    _listeners.add(listener);
    return () => _listeners.remove(listener);
  }

  void _invalidate() {
    _current = false;
    final listeners = _listeners.toList();
    _listeners.clear();
    for (final listener in listeners) {
      listener();
    }
  }
}

AssistantEvidence? assistantEvidenceFor(
  WidgetRef ref,
  MealRecommendation meal,
) => ref.read(_evidenceCacheProvider).forMeal(meal);

final _evidenceCacheProvider = Provider<_EvidenceCache>((ref) {
  final cache = _EvidenceCache(ref);
  ref.listen(authProvider.select((auth) => auth.customer?.id), (_, _) {
    cache.clear();
  });
  ref.listen(recommendationsProvider, (previous, next) {
    if (previous?.appliedAccountId != next.appliedAccountId ||
        previous?.generation != next.generation ||
        !identical(previous?.response, next.response)) {
      cache.clear();
    } else {
      cache.retain(next);
    }
  });
  ref.onDispose(cache.clear);
  return cache;
});

class _EvidenceCache {
  _EvidenceCache(this.ref);

  final Ref ref;
  final _evidence = Map<MealRecommendation, AssistantEvidence>.identity();

  AssistantEvidence? forMeal(MealRecommendation meal) {
    final accountId = ref.read(authProvider).customer?.id;
    final state = ref.read(recommendationsProvider);
    if (accountId == null || accountId != state.appliedAccountId) return null;
    final result = _appliedResult(state, meal);
    if (result == null || meal.id <= 0 || meal.name.trim().isEmpty) return null;
    return _evidence.putIfAbsent(
      meal,
      () => _mapEvidence(
        meal,
        result,
        ref.exists(pantryCatalogProvider)
            ? ref.read(pantryCatalogProvider).valueOrNull ?? const []
            : const [],
        () {
          final current = ref.read(recommendationsProvider);
          return ref.read(authProvider).customer?.id == accountId &&
              current.appliedAccountId == accountId &&
              current.generation == state.generation &&
              identical(state.response, current.response) &&
              _appliedResult(current, meal) == result;
        },
      ),
    );
  }

  void clear() {
    for (final evidence in _evidence.values) {
      evidence._invalidate();
    }
    _evidence.clear();
  }

  void retain(RecommendationsState state) {
    _evidence.removeWhere((meal, evidence) {
      if (_appliedResult(state, meal) != null) return false;
      evidence._invalidate();
      return true;
    });
  }
}

typedef _AppliedResult = ({
  Map<String, dynamic> request,
  String? revision,
  String? priceRevision,
  String? status,
  String? answerability,
  SearchMode? searchMode,
});

_AppliedResult? _appliedResult(
  RecommendationsState state,
  MealRecommendation meal,
) {
  if (!state.isSuccess || state.isStale || state.isLoadingMore) return null;
  if (meal.incompletePrice) {
    final page = state.incompleteCosts;
    final request = page?.appliedRequest;
    if (page == null ||
        request == null ||
        !page.recipes.any((row) => identical(row, meal))) {
      return null;
    }
    return (
      request: request,
      revision: page.revision,
      priceRevision: page.confirmedPriceRevision,
      status: null,
      answerability: null,
      searchMode: null,
    );
  }
  final response = state.response;
  final request = response?.appliedRequest;
  if (response == null ||
      request == null ||
      !state.visibleMeals.any((row) => identical(row, meal))) {
    return null;
  }
  return (
    request: request,
    revision: response.catalogRevision,
    priceRevision: response.confirmedPriceRevision,
    status: response.cravingStatus,
    answerability: response.cravingAnswerability,
    searchMode: response.appliedSearchMode,
  );
}

AssistantEvidence _mapEvidence(
  MealRecommendation meal,
  _AppliedResult result,
  List<PantryIngredient> pantryCatalog,
  bool Function() isApplied,
) {
  final request = result.request;
  final covered = meal.coveredIngredients;
  final missing = meal.missingIngredients;
  final restrictions = request['restrictions'] as List<String>;
  final excluded = request['excluded_ingredients'] as List<String>;
  final budget = request['budget'] as int?;
  final ingredients = [
    for (final line in covered.where((line) => line.name.isNotEmpty))
      '${line.name} (${line.sourceMeasure?.isNotEmpty == true || line.quantity.isNotEmpty ? line.amountLabel.trim() : 'Quantity unspecified'})',
    for (final line in missing.where((line) => line.name.isNotEmpty))
      '${line.name} (${line.amountLabel.trim()})',
  ];
  final ingredientDetails = [
    for (final line in covered.where((line) => line.name.isNotEmpty))
      (line.name, line.relatedForms),
    for (final line in missing.where((line) => line.name.isNotEmpty))
      (line.name, line.relatedForms),
  ];
  final cost = meal.estimatedAdditionalCost == null
      ? 'Total additional cost is unavailable.'
      : '${meal.formattedCost} estimated additional portion cost.';
  final subtotal = meal.knownSubtotal;
  final ranking = switch ((result.status, result.answerability)) {
    (_, 'no_confirmed_match') =>
      ' The search did not confirm the requested dish.',
    ('semantic', _) =>
      ' The search ordered results by relevance to the craving.',
    ('source_title', _) => ' The search reported catalog title matches.',
    _ => '',
  };
  final sourceValues = <String, String>{
    'B':
        '$cost '
        '${subtotal == null ? '' : '${formatEstimatedTwd(subtotal)} known subtotal. '}'
        'Budget: ${budget == null ? 'no limit' : formatEstimatedTwd('$budget')}. '
        '${meal.incompletePrice && budget != null ? 'The full cost may exceed the budget. ' : ''}'
        'Pack prices at checkout may differ.'
        '${missing.isEmpty ? '' : ' Price evidence: ${missing.map(_priceLine).join('; ')}.'}',
    'P': !meal.ingredientCoverageKnown
        ? 'Pantry coverage is unavailable for this recipe.'
        : 'On hand: ${covered.isEmpty ? 'none of the required ingredients' : covered.map((line) => line.name).join(', ')}. '
              'Still needed: ${missing.isEmpty ? 'none' : missing.map((line) => line.name).join(', ')}. '
              'Pantry quantities are unverified.'
              '${request['cook_now'] == true ? ' Cook Now requires every listed ingredient to be on hand.' : ''}',
    'D':
        '${restrictions.isEmpty ? 'No dietary filters were selected.' : 'Selected catalog filters: ${restrictions.map((name) => name == 'vegetarian' || name == 'vegan' ? name : 'exclude $name').join(', ')}.'}'
        '${excluded.isEmpty ? '' : ' Excluded ingredients: ${excluded.join(', ')}.'}'
        ' Product labels and cross-contact are unverified.',
    'I': ingredients.isEmpty
        ? 'Ingredient details are unavailable.'
        : '${meal.ingredientCoverageKnown ? 'Required ingredients' : 'Available ingredient details'}: ${ingredients.join('; ')}.',
    'R': meal.incompletePrice
        ? 'This recipe was listed with incomplete prices. Its full cost is unknown.'
        : 'This recipe was returned by the applied search.$ranking',
    for (final (index, line) in ingredients.take(99).indexed)
      'I${index + 1}': line,
    ..._stepSources(meal.instructions),
  };
  var evidenceSize = sourceValues.values.fold<int>(
    0,
    (sum, value) => sum + value.length,
  );
  final catalogByName = {for (final item in pantryCatalog) item.name: item};
  for (final (index, (name, forms)) in ingredientDetails.take(99).indexed) {
    final id = 'I${index + 1}';
    final original = sourceValues[id]!;
    final item = catalogByName[name];
    final notes = [
      if (forms.isNotEmpty)
        'Related forms: ${forms.join(', ')}. Preparation and amounts differ; these do not count as pantry matches.',
      if (item != null && item.category != 'Other ingredients')
        'Catalog category: ${item.category}.',
      if (item != null && item.aliases.isNotEmpty)
        'Catalog search names: ${item.aliases.take(4).join(', ')}.',
      if (item != null)
        for (final guide in item.substitutionAdvice.take(2))
          'Catalog guidance for ${guide.alternative}: ${guide.context} ${guide.guidance} ${guide.limitations} Source: ${guide.sourceUrl}',
    ];
    if (notes.isEmpty) continue;
    final detail = '. ${notes.join(' ')}';
    if (original.length + detail.length <= 12000 &&
        evidenceSize + detail.length <= 65536) {
      sourceValues[id] = '$original$detail';
      evidenceSize += detail.length;
    }
  }
  for (final entry in culinaryReferences.entries) {
    if (sourceValues.length >= 320 ||
        evidenceSize + entry.value.length > 65536) {
      break;
    }
    sourceValues[entry.key] = entry.value;
    evidenceSize += entry.value.length;
  }
  final sources = Map<String, String>.unmodifiable(sourceValues);

  final attribution = meal.attribution;
  return AssistantEvidence._(
    recipeName: meal.name,
    sources: sources,
    isApplied: isApplied,
    meal: Map<String, dynamic>.unmodifiable({
      'id': meal.id,
      'name': meal.name,
      'evidence': sources,
      'instructions': meal.instructions,
      'attribution': attribution == null ? null : _attribution(attribution),
    }),
    response: Map<String, dynamic>.unmodifiable({
      'request': request,
      // RecipeAnswer requires a string. The live response has no catalog date.
      'as_of': 'unknown',
      'status': result.status ?? 'incomplete_cost',
      'revision': result.revision,
      'price_revision': result.priceRevision,
      'applied_search_mode': result.searchMode?.name,
      'craving_answerability': result.answerability,
    }),
  );
}

Map<String, String> _stepSources(String instructions) {
  final steps = <String, String>{};
  String? parent;
  for (final block in formatCookingInstructions(instructions)) {
    if (block.kind == InstructionKind.step ||
        block.kind == InstructionKind.paragraph) {
      parent = 'S${steps.length + 1}';
      steps[parent] = block.text;
    } else if (block.kind == InstructionKind.bullet && parent != null) {
      steps[parent] = '${steps[parent]}\n${block.text}';
    } else {
      parent = null;
    }
  }
  return steps;
}

String _priceLine(RecipeMissingIngredientItem line) {
  if (line.estimatedCost == null) {
    final reason = switch (line.costUnavailableReason) {
      'unknown_quantity' => 'quantity unspecified',
      'unsupported_unit' => 'unit could not be priced',
      'unpriced' => 'unpriced',
      _ => 'reason unavailable',
    };
    return '${line.name}: cost unavailable ($reason)';
  }
  final pricing = line.pricing;
  final conversion = pricing?.conversion;
  final provenance = [
    pricing == null || pricing.evidenceClass.isEmpty
        ? 'price provenance unavailable'
        : pricing.label,
    if (pricing?.basis != null) pricing!.basis!.replaceAll('_', ' '),
    if (pricing?.source != null) pricing!.source!,
    if (pricing?.observedAt != null) 'observed ${pricing!.observedAt}',
    if (pricing?.modeledOn != null) 'modeled ${pricing!.modeledOn}',
    if (pricing?.priceId != null) 'reference ${pricing!.priceId}',
    if (conversion?['factor_source'] case final String source) source,
    if (conversion?['limitations'] case final String limits) limits,
    if (line.quantityEstimate?['quantity'] != null &&
        line.quantityEstimate?['unit'] != null)
      line.quantityEstimateLabel!,
  ];
  return '${line.name}: ${line.formattedCost} (${provenance.join(', ')})';
}

Map<String, dynamic> _attribution(RecipeAttribution value) => Map.unmodifiable({
  'source': value.source,
  'page_title': value.pageTitle,
  'source_url': value.sourceUrl,
  'revision_url': value.revisionUrl,
  'revision_id': value.revisionId,
  'history_url': value.historyUrl,
  'license_name': value.licenseName,
  'license_url': value.licenseUrl,
  'credit': value.credit,
  'changes': value.changes,
  'additional_credit': value.additionalCredit,
  'additional_source_url': value.additionalSourceUrl,
});
