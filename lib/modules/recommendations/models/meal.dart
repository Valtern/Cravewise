class Meal {
  const Meal({
    required this.name,
    required this.description,
    required this.additionalCost,
    required this.preparationMinutes,
    required this.difficulty,
    required this.missingIngredients,
  });

  final String name;
  final String description;
  final int additionalCost;
  final int preparationMinutes;
  final String difficulty;
  final List<String> missingIngredients;
}
