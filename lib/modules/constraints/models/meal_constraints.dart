class MealConstraints {
  const MealConstraints({
    this.budget = 100,
    this.restrictions = const <String>{},
    this.recipeScope = 'meals',
    this.cookNow = false,
    this.craving = '',
  });

  /// Null is No limit; zero permits zero estimated additional spending.
  final int? budget;

  /// Set of canonical backend restriction keys:
  /// pork, beef, chicken, seafood, dairy, egg, peanut, soy, gluten, vegetarian, vegan.
  final Set<String> restrictions;
  final String recipeScope;
  final bool cookNow;
  final String craving;

  MealConstraints copyWith({
    int? budget,
    bool noLimit = false,
    Set<String>? restrictions,
    String? recipeScope,
    bool? cookNow,
    String? craving,
  }) {
    return MealConstraints(
      budget: noLimit ? null : budget ?? this.budget,
      restrictions: restrictions ?? this.restrictions,
      recipeScope: recipeScope ?? this.recipeScope,
      cookNow: cookNow ?? this.cookNow,
      craving: craving ?? this.craving,
    );
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is MealConstraints &&
          runtimeType == other.runtimeType &&
          budget == other.budget &&
          recipeScope == other.recipeScope &&
          cookNow == other.cookNow &&
          craving == other.craving &&
          _setEquals(restrictions, other.restrictions);

  @override
  int get hashCode => Object.hash(
    budget,
    recipeScope,
    cookNow,
    craving,
    Object.hashAllUnordered(restrictions),
  );

  static bool _setEquals(Set<String> a, Set<String> b) {
    if (a.length != b.length) return false;
    return a.containsAll(b);
  }
}
