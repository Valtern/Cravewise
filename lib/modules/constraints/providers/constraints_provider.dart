import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/meal_constraints.dart';

class RestrictionOption {
  const RestrictionOption({required this.canonicalKey, required this.label});

  final String canonicalKey;
  final String label;
}

/// Canonical restrictions supported by CraveWise FastAPI backend.
const supportedRestrictions = [
  RestrictionOption(canonicalKey: 'vegetarian', label: 'Vegetarian'),
  RestrictionOption(canonicalKey: 'vegan', label: 'Vegan'),
  RestrictionOption(canonicalKey: 'dairy', label: 'Dairy-free'),
  RestrictionOption(canonicalKey: 'gluten', label: 'Gluten-free'),
  RestrictionOption(canonicalKey: 'egg', label: 'Egg-free'),
  RestrictionOption(canonicalKey: 'peanut', label: 'Peanut-free'),
  RestrictionOption(canonicalKey: 'soy', label: 'Soy-free'),
  RestrictionOption(canonicalKey: 'pork', label: 'No pork'),
  RestrictionOption(canonicalKey: 'beef', label: 'No beef'),
  RestrictionOption(canonicalKey: 'chicken', label: 'No chicken'),
  RestrictionOption(canonicalKey: 'seafood', label: 'No seafood'),
];

String formatRestrictionLabel(String canonicalKey) {
  for (final option in supportedRestrictions) {
    if (option.canonicalKey == canonicalKey) return option.label;
  }
  return canonicalKey;
}

final constraintsProvider =
    StateNotifierProvider<ConstraintsController, MealConstraints>(
      (ref) => ConstraintsController(),
    );

class ConstraintsController extends StateNotifier<MealConstraints> {
  ConstraintsController([MealConstraints? initial])
    : super(initial ?? const MealConstraints());

  void restore(MealConstraints constraints) => state = constraints;

  void setBudget(int budget) {
    state = state.copyWith(budget: budget.clamp(0, 1000));
  }

  void setNoLimit() => state = state.copyWith(noLimit: true);
  void setCookNow(bool enabled) => state = state.copyWith(cookNow: enabled);
  void setCraving(String text) => state = state.copyWith(
    craving: text.trim().replaceAll(RegExp(r'\s+'), ' '),
  );
  void setRecipeScope(String scope) =>
      state = state.copyWith(recipeScope: scope);

  void toggleRestriction(String canonicalKey) {
    final next = {...state.restrictions};
    if (!next.add(canonicalKey)) {
      next.remove(canonicalKey);
    }
    state = state.copyWith(restrictions: Set.unmodifiable(next));
  }

  void clearRestrictions() {
    state = state.copyWith(restrictions: const <String>{});
  }
}
