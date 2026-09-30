class RecommendationResponse {
  const RecommendationResponse({
    required this.currency,
    required this.totalFeasible,
    required this.recommendations,
  });

  final String currency;
  final int totalFeasible;
  final List<MealRecommendation> recommendations;

  factory RecommendationResponse.fromJson(Map<String, dynamic> json) {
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
  });

  final int id;
  final String name;
  final String description;
  final String instructions;
  final int prepMinutes;
  final int servings;
  final String cuisine;
  final List<String> tags;
  final List<RecipeIngredientItem> coveredIngredients;
  final List<RecipeMissingIngredientItem> missingIngredients;

  /// String representation of additional cost in TWD (e.g. "1.44" or "0.00").
  final String estimatedAdditionalCost;

  double get additionalCostValue =>
      double.tryParse(estimatedAdditionalCost) ?? 0.0;

  String get formattedCost {
    final val = additionalCostValue;
    if (val == 0.0) {
      return 'NT\$0.00';
    }
    return 'NT\$$estimatedAdditionalCost';
  }

  factory MealRecommendation.fromJson(Map<String, dynamic> json) {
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
    String costStr = '0.00';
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
      prepMinutes: (json['prep_minutes'] as num?)?.toInt() ?? 0,
      servings: (json['servings'] as num?)?.toInt() ?? 1,
      cuisine: (json['cuisine'] as String?)?.trim() ?? 'Everyday',
      tags: List.unmodifiable(tagsList),
      coveredIngredients: List.unmodifiable(covered),
      missingIngredients: List.unmodifiable(missing),
      estimatedAdditionalCost: costStr,
    );
  }
}

class RecipeIngredientItem {
  const RecipeIngredientItem({
    required this.name,
    required this.quantity,
    required this.unit,
  });

  final String name;
  final String quantity;
  final String unit;

  String get displayName {
    if (name.isEmpty) return name;
    return name[0].toUpperCase() + name.substring(1);
  }

  factory RecipeIngredientItem.fromJson(Map<String, dynamic> json) {
    return RecipeIngredientItem(
      name: (json['name'] as String?)?.trim() ?? '',
      quantity: json['quantity']?.toString() ?? '',
      unit: (json['unit'] as String?)?.trim() ?? '',
    );
  }
}

class RecipeMissingIngredientItem {
  const RecipeMissingIngredientItem({
    required this.name,
    required this.quantity,
    required this.unit,
    required this.estimatedCost,
  });

  final String name;
  final String quantity;
  final String unit;
  final String estimatedCost;

  String get displayName {
    if (name.isEmpty) return name;
    return name[0].toUpperCase() + name.substring(1);
  }

  String get formattedCost => 'NT\$$estimatedCost';

  factory RecipeMissingIngredientItem.fromJson(Map<String, dynamic> json) {
    dynamic cost = json['estimated_cost'];
    String costStr = '0.00';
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
    );
  }
}
