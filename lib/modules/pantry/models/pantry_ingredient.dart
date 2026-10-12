class PantryIngredient {
  const PantryIngredient({
    required this.id,
    required this.name,
    this.relatedForms = const [],
  });

  final int id;
  final String name;
  final List<String> relatedForms;

  /// Returns a clean capitalized label for UI presentation without altering
  /// the canonical lowercase backend identifier.
  String get displayName {
    if (name.isEmpty) return name;
    // Capitalize the first letter of the name (e.g., "green onion" -> "Green onion")
    return name[0].toUpperCase() + name.substring(1);
  }

  factory PantryIngredient.fromJson(Map<String, dynamic> json) {
    return PantryIngredient(
      id: json['id'] as int,
      name: (json['name'] as String).trim(),
      relatedForms: List<String>.unmodifiable(
        (json['related_forms'] as List? ?? const []).whereType<String>(),
      ),
    );
  }

  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      other is PantryIngredient &&
          runtimeType == other.runtimeType &&
          id == other.id &&
          name == other.name;

  @override
  int get hashCode => Object.hash(id, name);
}
