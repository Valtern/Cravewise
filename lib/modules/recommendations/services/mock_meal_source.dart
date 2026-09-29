import '../models/meal.dart';

/// A replaceable local source; the UI only reads the provider that exposes it.
class MockMealSource {
  Future<List<Meal>> loadMeals() async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    return const [
      Meal(
        name: 'Golden egg rice bowl',
        description:
            'Comforting rice, soft egg, tomato and a bright little crunch.',
        additionalCost: 4,
        preparationMinutes: 20,
        difficulty: 'Easy',
        missingIngredients: ['Spring onion'],
      ),
      Meal(
        name: 'Warm chickpea skillet',
        description: 'A hearty one-pan idea with tomatoes and leafy greens.',
        additionalCost: 7,
        preparationMinutes: 25,
        difficulty: 'Easy',
        missingIngredients: ['Chickpeas', 'Cumin'],
      ),
      Meal(
        name: 'Garden pasta',
        description:
            'Simple pasta with a gentle tomato sauce and fresh spinach.',
        additionalCost: 9,
        preparationMinutes: 30,
        difficulty: 'Simple',
        missingIngredients: ['Pasta', 'Parmesan'],
      ),
    ];
  }
}
