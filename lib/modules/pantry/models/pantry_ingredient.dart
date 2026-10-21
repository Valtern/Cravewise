class PantryIngredient {
  const PantryIngredient({
    required this.id,
    required this.name,
    this.relatedForms = const [],
    this.label,
    this.category = 'Other ingredients',
    this.aliases = const [],
    this.recipeCount = 0,
    this.commonRank,
    this.substitutionAdvice = const [],
  });

  final int id;
  final String name;
  final List<String> relatedForms;
  final String? label;
  final String category;
  final List<String> aliases;
  final int recipeCount;
  final int? commonRank;
  final List<IngredientAdvice> substitutionAdvice;

  /// Returns a clean capitalized label for UI presentation without altering
  /// the canonical lowercase backend identifier.
  String get displayName {
    if (label != null && label!.isNotEmpty) return label!;
    if (name.isEmpty) return name;
    // Capitalize the first letter of the name (e.g., "green onion" -> "Green onion")
    return name[0].toUpperCase() + name.substring(1);
  }

  /// Discovery only: callers still submit [name], never an alias or display label.
  bool matches(String query) {
    final parts = query.toLowerCase().trim().split(RegExp(r'\s+'));
    return [name, displayName, ...aliases].any((label) {
      final text = label.toLowerCase();
      return parts.every(text.contains);
    });
  }

  int searchRank(String query) {
    final q = query.toLowerCase().trim();
    final labels = [name, displayName, ...aliases].map((s) => s.toLowerCase());
    if (labels.any((s) => s == q)) return 0;
    if (labels.any((s) => s.startsWith(q))) return 1;
    return 2;
  }

  factory PantryIngredient.fromJson(Map<String, dynamic> json) {
    return PantryIngredient(
      id: json['id'] as int,
      name: (json['name'] as String).trim(),
      label: json['display_name'] as String?,
      category: json['category'] as String? ?? 'Other ingredients',
      aliases: List<String>.unmodifiable(
        (json['aliases'] as List? ?? const []).whereType<String>(),
      ),
      recipeCount: json['recipe_count'] as int? ?? 0,
      commonRank: json['common_rank'] as int?,
      substitutionAdvice: List.unmodifiable(
        (json['substitution_advice'] as List? ?? const [])
            .whereType<Map<String, dynamic>>()
            .map(IngredientAdvice.fromJson),
      ),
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

class IngredientAdvice {
  const IngredientAdvice({
    required this.alternative,
    required this.context,
    required this.guidance,
    required this.limitations,
    required this.sourceUrl,
  });

  final String alternative;
  final String context;
  final String guidance;
  final String limitations;
  final String sourceUrl;

  factory IngredientAdvice.fromJson(Map<String, dynamic> json) =>
      IngredientAdvice(
        alternative: json['alternative'] as String,
        context: json['context'] as String,
        guidance: json['guidance'] as String,
        limitations: json['limitations'] as String,
        sourceUrl: json['source_url'] as String,
      );
}
