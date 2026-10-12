class MealConstraints {
  const MealConstraints({
    this.budget = 100,
    this.restrictions = const <String>{},
    this.recipeScope = 'meals',
  });

  /// Null is No limit; zero is pantry only; positive values are hard TWD limits.
  final int? budget;

  /// Set of canonical backend restriction keys:
  /// pork, beef, chicken, seafood, dairy, egg, peanut, soy, gluten, vegetarian, vegan.
  final Set<String> restrictions;
  final String recipeScope;

  MealConstraints copyWith({
    int? budget,
    bool noLimit = false,
    Set<String>? restrictions,
    String? recipeScope,
  }) {
    return MealConstraints(
      budget: noLimit ? null : budget ?? this.budget,
      restrictions: restrictions ?? this.restrictions,
      recipeScope: recipeScope ?? this.recipeScope,
    );
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is MealConstraints &&
          runtimeType == other.runtimeType &&
          budget == other.budget &&
          recipeScope == other.recipeScope &&
          _setEquals(restrictions, other.restrictions);

  @override
  int get hashCode =>
      Object.hash(budget, recipeScope, Object.hashAll(restrictions));

  static bool _setEquals(Set<String> a, Set<String> b) {
    if (a.length != b.length) return false;
    return a.containsAll(b);
  }
}
