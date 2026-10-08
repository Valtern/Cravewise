import '../../constraints/models/meal_constraints.dart';
import '../../constraints/providers/constraints_provider.dart';

class CustomerPreferences {
  const CustomerPreferences({required this.pantry, required this.constraints});
  final Set<String> pantry;
  final MealConstraints constraints;

  factory CustomerPreferences.fromJson(
    Map<String, dynamic> json,
    Set<String> canonicalNames,
  ) {
    final pantry = json['pantry'];
    final budget = json['budget'];
    final restrictions = json['restrictions'];
    final validRestrictions = supportedRestrictions
        .map((e) => e.canonicalKey)
        .toSet();
    if (pantry is! List ||
        pantry.length > 200 ||
        pantry.any((e) => e is! String || !canonicalNames.contains(e)) ||
        !json.containsKey('budget') ||
        (budget != null && (budget is! int || budget < 0 || budget > 1000)) ||
        restrictions is! List ||
        restrictions.length > 20 ||
        restrictions.any(
          (e) => e is! String || !validRestrictions.contains(e),
        )) {
      throw const FormatException('Invalid stored meal preferences.');
    }
    return CustomerPreferences(
      pantry: Set.unmodifiable(pantry.cast<String>()),
      constraints: MealConstraints(
        budget: budget as int?,
        restrictions: Set.unmodifiable(restrictions.cast<String>()),
      ),
    );
  }

  Map<String, dynamic> toJson() => {
    'pantry': pantry.toList()..sort(),
    'budget': constraints.budget,
    'restrictions': constraints.restrictions.toList()..sort(),
  };
}
