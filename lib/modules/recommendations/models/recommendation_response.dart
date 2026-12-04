// Hide zero fractional digits without recomputing backend costs. This also keeps
// cached responses from earlier cent-based API versions internally consistent.
String formatEstimatedTwd(String value) =>
    'NT\$${value.replaceFirst(RegExp(r'\.0+$'), '')}';

enum SearchMode { ordinary, experimental }

final _sha256 = RegExp(r'^[0-9a-f]{64}$');

String? _parsePriceRevision(Object? value) =>
    value is String && _sha256.hasMatch(value) ? value : null;

class RecommendationResponse {
  const RecommendationResponse({
    required this.currency,
    required this.totalFeasible,
    required this.recommendations,
    this.catalogRevision,
    this.confirmedPriceRevision,
    this.cravingStatus = 'empty',
    this.cravingAnswerability,
    this.discovery,
    this.requestedSearchMode = SearchMode.ordinary,
    this.appliedSearchMode = SearchMode.ordinary,
    this.experimentalStatus = 'not_requested',
    this.experimentalFallbackReason,
    this.appliedRequest,
  });

  final String currency;
  final int totalFeasible;
  final List<MealRecommendation> recommendations;
  final String? catalogRevision;
  final String? confirmedPriceRevision;
  final String cravingStatus;
  final String? cravingAnswerability;
  final RecipeDiscovery? discovery;
  final SearchMode requestedSearchMode;
  final SearchMode appliedSearchMode;
  final String experimentalStatus;
  final String? experimentalFallbackReason;
  final Map<String, dynamic>? appliedRequest;

  String? get experimentalMessage {
    if (requestedSearchMode != SearchMode.experimental) return null;
    if (cravingStatus == 'restriction_guidance' ||
        cravingStatus == 'food_safety_guidance' ||
        cravingAnswerability == 'no_confirmed_match') {
      return null;
    }
    if (appliedSearchMode == SearchMode.experimental &&
        experimentalStatus == 'applied') {
      return 'Experimental ordering applied. Check each recipe’s ingredients and preparation.';
    }
    if (experimentalStatus == 'not_applicable') {
      return 'Experimental applies to craving searches. Showing Ordinary browsing for this request.';
    }
    if (experimentalFallbackReason == 'loading') {
      return 'Experimental is warming up. Showing Ordinary results; you can try Find my craving again.';
    }
    return 'Experimental was not applied. Showing Ordinary results.';
  }

  String? get cravingMessage => switch ((cravingStatus, cravingAnswerability)) {
    ('source_title', _) => 'Recipes with this original dish name appear first.',
    ('semantic', 'no_confirmed_match') =>
      'We couldn’t confirm the dish you asked for among recipes that fit your needs. Showing the closest results.',
    ('semantic', _) => 'Ordered for your craving, within your selected needs.',
    ('vague', _) =>
      'Try a taste, texture or dish you feel like eating. Showing your usual matches.',
    ('restriction_guidance', _) =>
      'Set food restrictions in Your Needs to filter these recipes. Check the ingredients before cooking.',
    ('food_safety_guidance', _) =>
      'Craving search can’t assess food safety. These are your usual matches for browsing.',
    ('weak_match', _) =>
      'No close craving match in these recipes. Showing the nearest available matches.',
    ('unavailable', _) =>
      'Craving matching is temporarily unavailable. Showing your usual matches.',
    _ => null,
  };

  factory RecommendationResponse.fromJson(
    Map<String, dynamic> json, {
    Map<String, dynamic>? appliedRequest,
  }) {
    final recList = json['recommendations'];
    final list = <MealRecommendation>[];
    if (recList is List) {
      for (final item in recList) {
        if (item is Map<String, dynamic>) {
          list.add(MealRecommendation.fromJson(item));
        }
      }
    }

    return RecommendationResponse(
      currency: (json['currency'] as String?)?.trim() ?? 'TWD',
      totalFeasible: (json['total_feasible'] as num?)?.toInt() ?? list.length,
      recommendations: List.unmodifiable(list),
      appliedRequest: appliedRequest,
      catalogRevision: json['catalog_revision'] as String?,
      confirmedPriceRevision: _parsePriceRevision(
        json['confirmed_price_revision'],
      ),
      cravingStatus: json['craving_status'] as String? ?? 'empty',
      cravingAnswerability: json['craving_answerability'] as String?,
      requestedSearchMode: json['requested_search_mode'] == 'experimental'
          ? SearchMode.experimental
          : SearchMode.ordinary,
      appliedSearchMode: json['applied_search_mode'] == 'experimental'
          ? SearchMode.experimental
          : SearchMode.ordinary,
      experimentalStatus:
          json['experimental_status'] as String? ?? 'not_requested',
      experimentalFallbackReason:
          json['experimental_fallback_reason'] as String?,
      discovery: json['discovery'] is Map<String, dynamic>
          ? RecipeDiscovery.fromJson(json['discovery'])
          : null,
    );
  }
}

class RecipeDiscovery {
  const RecipeDiscovery({
    required this.catalogTotal,
    required this.categoryTotal,
    required this.categories,
    required this.excluded,
  });
  final int catalogTotal;
  final int categoryTotal;
  final Map<String, int> categories;
  final Map<String, int> excluded;

  factory RecipeDiscovery.fromJson(Map<String, dynamic> json) {
    Map<String, int> counts(dynamic value) => Map.unmodifiable(
      value is Map
          ? value.map(
              (key, count) => MapEntry(key.toString(), (count as num).toInt()),
            )
          : <String, int>{},
    );
    return RecipeDiscovery(
      catalogTotal: (json['catalog_total'] as num).toInt(),
      categoryTotal: (json['category_total'] as num).toInt(),
      categories: counts(json['categories']),
      excluded: counts(json['excluded']),
    );
  }
}

class IncompleteCostPage {
  const IncompleteCostPage({
    required this.total,
    required this.recipes,
    this.revision,
    this.confirmedPriceRevision,
    this.guidance,
    this.appliedRequest,
  });

  final int total;
  final List<MealRecommendation> recipes;
  final String? revision;
  final String? confirmedPriceRevision;
  final String? guidance;
  final Map<String, dynamic>? appliedRequest;

  factory IncompleteCostPage.fromJson(
    Map<String, dynamic> json, {
    Map<String, dynamic>? appliedRequest,
  }) {
    return IncompleteCostPage(
      total: (json['total_unresolved'] as num).toInt(),
      revision: json['catalog_revision'] as String?,
      confirmedPriceRevision: _parsePriceRevision(
        json['confirmed_price_revision'],
      ),
      guidance: json['guidance'] as String?,
      appliedRequest: appliedRequest,
      recipes: List.unmodifiable(
        (json['recipes'] as List).map(
          (item) => MealRecommendation.fromJson(
            item as Map<String, dynamic>,
            incompletePrice: true,
          ),
        ),
      ),
    );
  }
}

class MealRecommendation {
  const MealRecommendation({
    required this.id,
    required this.name,
    required this.description,
    required this.prepMinutes,
    required this.servings,
    required this.cuisine,
    required this.tags,
    required this.coveredIngredients,
    required this.missingIngredients,
    required this.estimatedAdditionalCost,
    this.instructions = '',
    this.attribution,
    this.costIsApproximate = false,
    this.incompletePrice = false,
    this.knownSubtotal,
    this.ingredientCoverageKnown = false,
  });

  final int id;
  final String name;
  final String description;
  final String instructions;
  final RecipeAttribution? attribution;
  final bool costIsApproximate;
  final bool incompletePrice;
  final String? knownSubtotal;
  final bool ingredientCoverageKnown;
  final int? prepMinutes;
  final int? servings;
  String get timingLabel =>
      prepMinutes == null ? 'Time unspecified' : '$prepMinutes min';
  String get servingsLabel => servings == null
      ? 'Yield unspecified'
      : '$servings ${servings == 1 ? 'serving' : 'servings'}';
  final String cuisine;
  final List<String> tags;
  final List<RecipeIngredientItem> coveredIngredients;
  final List<RecipeMissingIngredientItem> missingIngredients;

  /// Backend-calculated whole-TWD additional cost; older cached cents are retained.
  final String? estimatedAdditionalCost;

  double? get additionalCostValue => estimatedAdditionalCost == null
      ? null
      : double.tryParse(estimatedAdditionalCost!);

  String get formattedCost => estimatedAdditionalCost == null
      ? 'Cost unavailable'
      : '${costIsApproximate ? 'Approx. ' : ''}${formatEstimatedTwd(estimatedAdditionalCost!)}';

  String get costLabel {
    if (incompletePrice) {
      return knownSubtotal == null
          ? 'Price unavailable'
          : '${formatEstimatedTwd(knownSubtotal!)} known subtotal';
    }
    return estimatedAdditionalCost == null
        ? 'Total cost unavailable'
        : '$formattedCost estimated additional';
  }

  factory MealRecommendation.fromJson(
    Map<String, dynamic> json, {
    bool incompletePrice = false,
  }) {
    final covered = <RecipeIngredientItem>[];
    if (json['covered_ingredients'] is List) {
      for (final c in json['covered_ingredients'] as List) {
        if (c is Map<String, dynamic>) {
          covered.add(RecipeIngredientItem.fromJson(c));
        }
      }
    }

    final missing = <RecipeMissingIngredientItem>[];
    if (json['missing_ingredients'] is List) {
      for (final m in json['missing_ingredients'] as List) {
        if (m is Map<String, dynamic>) {
          missing.add(RecipeMissingIngredientItem.fromJson(m));
        }
      }
    }

    final tagsList = <String>[];
    if (json['tags'] is List) {
      for (final t in json['tags'] as List) {
        if (t != null) tagsList.add(t.toString());
      }
    }

    dynamic rawCost = json['estimated_additional_cost'];
    String? costStr;
    if (rawCost is String) {
      costStr = rawCost;
    } else if (rawCost is num) {
      costStr = rawCost.toStringAsFixed(2);
    }

    return MealRecommendation(
      id: (json['id'] as num?)?.toInt() ?? 0,
      name: (json['name'] as String?)?.trim() ?? 'Unnamed recipe',
      description: (json['description'] as String?)?.trim() ?? '',
      instructions: (json['instructions'] as String?) ?? '',
      attribution: json['attribution'] is Map<String, dynamic>
          ? RecipeAttribution.fromJson(json['attribution'])
          : null,
      prepMinutes: (json['prep_minutes'] as num?)?.toInt(),
      servings: (json['servings'] as num?)?.toInt(),
      cuisine: (json['cuisine'] as String?)?.trim() ?? 'Everyday',
      tags: List.unmodifiable(tagsList),
      coveredIngredients: List.unmodifiable(covered),
      missingIngredients: List.unmodifiable(missing),
      ingredientCoverageKnown:
          json['covered_ingredients'] is List &&
          json['missing_ingredients'] is List &&
          covered.length == (json['covered_ingredients'] as List).length &&
          missing.length == (json['missing_ingredients'] as List).length &&
          covered.every((line) => line.name.isNotEmpty) &&
          missing.every((line) => line.name.isNotEmpty),
      estimatedAdditionalCost: incompletePrice ? null : costStr,
      costIsApproximate: json['cost_is_approximate'] == true,
      incompletePrice: incompletePrice,
      knownSubtotal: incompletePrice
          ? json['known_subtotal']?.toString()
          : null,
    );
  }
}

class RecipeIngredientItem {
  const RecipeIngredientItem({
    required this.name,
    required this.quantity,
    required this.unit,
    this.sourceMeasure,
    this.relatedForms = const [],
  });

  final String name;
  final String quantity;
  final String unit;
  final String? sourceMeasure;
  final List<String> relatedForms;
  String get amountLabel =>
      sourceMeasure?.isNotEmpty == true ? sourceMeasure! : '$quantity $unit';

  String get displayName {
    if (name.isEmpty) return name;
    return name[0].toUpperCase() + name.substring(1);
  }

  factory RecipeIngredientItem.fromJson(Map<String, dynamic> json) {
    return RecipeIngredientItem(
      name: (json['name'] as String?)?.trim() ?? '',
      quantity: json['quantity']?.toString() ?? '',
      unit: (json['unit'] as String?)?.trim() ?? '',
      sourceMeasure: json['source_measure'] as String?,
      relatedForms: List<String>.unmodifiable(
        (json['related_forms'] as List? ?? const []).whereType<String>(),
      ),
    );
  }
}

class RecipeMissingIngredientItem {
  const RecipeMissingIngredientItem({
    required this.name,
    required this.quantity,
    required this.unit,
    required this.estimatedCost,
    this.pricing,
    this.sourceMeasure,
    this.quantityEstimate,
    this.relatedForms = const [],
    this.costUnavailableReason,
  });

  final String name;
  final String quantity;
  final String unit;
  final String? estimatedCost;
  final String? costUnavailableReason;
  final PricingProvenance? pricing;
  final String? sourceMeasure;
  final Map<String, dynamic>? quantityEstimate;
  final List<String> relatedForms;
  String? get quantityEstimateLabel => quantityEstimate == null
      ? null
      : 'Cost uses approx. ${quantityEstimate!['quantity'].toString().replaceFirst(RegExp(r'\.0+$'), '')} ${quantityEstimate!['unit']}';
  String get amountLabel => sourceMeasure?.isNotEmpty == true
      ? sourceMeasure!
      : quantity.isEmpty
      ? 'Quantity unspecified'
      : '$quantity $unit';

  String get displayName {
    if (name.isEmpty) return name;
    return name[0].toUpperCase() + name.substring(1);
  }

  String get formattedCost => estimatedCost == null
      ? 'Cost unavailable'
      : formatEstimatedTwd(estimatedCost!);

  factory RecipeMissingIngredientItem.fromJson(Map<String, dynamic> json) {
    dynamic cost = json['estimated_cost'];
    String? costStr;
    if (cost is String) {
      costStr = cost;
    } else if (cost is num) {
      costStr = cost.toStringAsFixed(2);
    }

    return RecipeMissingIngredientItem(
      name: (json['name'] as String?)?.trim() ?? '',
      quantity: json['quantity']?.toString() ?? '',
      unit: (json['unit'] as String?)?.trim() ?? '',
      estimatedCost: costStr,
      costUnavailableReason: json['cost_unavailable_reason'] as String?,
      relatedForms: List<String>.unmodifiable(
        (json['related_forms'] as List? ?? const []).whereType<String>(),
      ),
      sourceMeasure: json['source_measure'] as String?,
      quantityEstimate: json['quantity_estimate'] is Map<String, dynamic>
          ? json['quantity_estimate'] as Map<String, dynamic>
          : null,
      pricing: json['pricing'] is Map<String, dynamic>
          ? PricingProvenance.fromJson(json['pricing'])
          : null,
    );
  }
}

class RecipeAttribution {
  const RecipeAttribution({
    required this.source,
    required this.pageTitle,
    required this.sourceUrl,
    required this.revisionId,
    required this.revisionUrl,
    required this.historyUrl,
    required this.licenseName,
    required this.licenseUrl,
    required this.credit,
    required this.changes,
    this.additionalCredit = '',
    this.additionalSourceUrl,
  });

  final String source;
  final String pageTitle;
  final String sourceUrl;
  final String revisionId;
  final String revisionUrl;
  final String historyUrl;
  final String licenseName;
  final String licenseUrl;
  final String credit;
  final String changes;
  final String additionalCredit;
  final String? additionalSourceUrl;

  factory RecipeAttribution.fromJson(Map<String, dynamic> json) =>
      RecipeAttribution(
        source: json['source'] as String? ?? '',
        pageTitle: json['page_title'] as String? ?? '',
        sourceUrl: json['source_url'] as String? ?? '',
        revisionId: json['revision_id'] as String? ?? '',
        revisionUrl: json['revision_url'] as String? ?? '',
        historyUrl: json['history_url'] as String? ?? '',
        licenseName: json['license_name'] as String? ?? '',
        licenseUrl: json['license_url'] as String? ?? '',
        credit: json['credit'] as String? ?? '',
        changes: json['changes'] as String? ?? '',
        additionalCredit: json['additional_credit'] as String? ?? '',
        additionalSourceUrl: json['additional_source_url'] as String?,
      );
}

class PricingProvenance {
  const PricingProvenance({
    required this.evidenceClass,
    required this.kind,
    this.conversion,
    this.basis,
    this.priceId,
    this.source,
    this.observedAt,
    this.modeledOn,
  });

  final String evidenceClass;
  final String? kind;
  final Map<String, dynamic>? conversion;
  final String? basis;
  final int? priceId;
  final String? source;
  final String? observedAt;
  final String? modeledOn;

  String get label => switch (evidenceClass) {
    'direct_official' => switch (kind) {
      'wholesale' => 'Official wholesale price',
      'retail' => 'Official retail price',
      _ => 'Official price',
    },
    'standard_unit' => 'Standard unit estimate',
    'edible_yield' => 'Reviewed edible yield estimate',
    'modeled' => 'Modeled Taiwan price estimate',
    'category_estimate' => 'Category price estimate',
    'synthetic' => 'Synthetic price estimate',
    _ => 'Price estimate',
  };

  factory PricingProvenance.fromJson(Map<String, dynamic> json) =>
      PricingProvenance(
        evidenceClass: json['evidence_class'] as String? ?? '',
        kind: json['kind'] as String?,
        basis: json['basis'] as String?,
        priceId: (json['price_id'] as num?)?.toInt(),
        source: json['source'] as String?,
        observedAt: json['observed_at'] as String?,
        modeledOn: json['modeled_on'] as String?,
        conversion: json['conversion'] is Map<String, dynamic>
            ? Map.unmodifiable(json['conversion'] as Map<String, dynamic>)
            : null,
      );
}

// Only the reviewed cookbook, license and official conversion sources can open.
Uri? catalogEvidenceUri(String value) {
  final uri = Uri.tryParse(value);
  const hosts = {
    'en.wikibooks.org',
    'de.wikibooks.org',
    'creativecommons.org',
    'eng.moa.gov.tw',
    'fns-prod.azureedge.us',
    'www.moa.gov.tw',
    'data.moa.gov.tw',
  };
  if (uri == null ||
      uri.scheme != 'https' ||
      !hosts.contains(uri.host) ||
      uri.userInfo.isNotEmpty ||
      (uri.hasPort && uri.port != 443)) {
    return null;
  }
  return uri;
}
