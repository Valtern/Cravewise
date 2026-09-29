import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/pantry_ingredient.dart';

final pantryCatalogProvider = Provider<List<PantryIngredient>>(
  (ref) => const [
    PantryIngredient('eggs', 'Eggs', 'Protein'),
    PantryIngredient('rice', 'Rice', 'Grain'),
    PantryIngredient('tomato', 'Tomatoes', 'Produce'),
    PantryIngredient('spinach', 'Spinach', 'Produce'),
    PantryIngredient('chickpeas', 'Chickpeas', 'Protein'),
    PantryIngredient('pasta', 'Pasta', 'Grain'),
    PantryIngredient('onion', 'Onion', 'Produce'),
    PantryIngredient('yogurt', 'Yogurt', 'Dairy'),
  ],
);

final pantryProvider = StateNotifierProvider<PantryController, Set<String>>(
  (ref) => PantryController(),
);

class PantryController extends StateNotifier<Set<String>> {
  PantryController() : super(const {'eggs', 'rice', 'tomato'});

  void toggle(String id) {
    final next = {...state};
    if (!next.add(id)) next.remove(id);
    state = Set.unmodifiable(next);
  }

  void remove(String id) => state = Set.unmodifiable({...state}..remove(id));
}
