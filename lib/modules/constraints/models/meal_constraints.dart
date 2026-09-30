class MealConstraints {
  const MealConstraints({
    this.budget = 100,
    this.restrictions = const <String>{},
  });

  /// Nonnegative additional spending limit in TWD. 0 TWD represents
  /// pantry-only recommendations without additional ingredient purchases.
  final int budget;

  /// Set of canonical backend restriction keys:
  /// pork, beef, chicken, seafood, dairy, egg, peanut, soy, gluten, vegetarian, vegan.
  final Set<String> restrictions;

  MealConstraints copyWith({
    int? budget,
    Set<String>? restrictions,
  }) {
    return MealConstraints(
      budget: budget ?? this.budget,
      restrictions: restrictions ?? this.restrictions,
    );
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is MealConstraints &&
          runtimeType == other.runtimeType &&
          budget == other.budget &&
          _setEquals(restrictions, other.restrictions);

  @override
  int get hashCode => Object.hash(budget, Object.hashAll(restrictions));

  static bool _setEquals(Set<String> a, Set<String> b) {
    if (a.length != b.length) return false;
    return a.containsAll(b);
  }
}
