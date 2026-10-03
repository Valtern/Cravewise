import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../models/pantry_ingredient.dart';
import '../services/pantry_service.dart';

final pantryServiceProvider = Provider<PantryService>((ref) {
  return PantryService(ref.watch(dioProvider));
});

final pantryCatalogProvider = FutureProvider<List<PantryIngredient>>((ref) {
  return ref.watch(pantryServiceProvider).getIngredients();
});

final pantryProvider = StateNotifierProvider<PantryController, Set<String>>(
  (ref) => PantryController(),
);

class PantryController extends StateNotifier<Set<String>> {
  PantryController([Set<String>? initial]) : super(initial ?? const <String>{});

  void restore(Set<String> pantry) => state = Set.unmodifiable(pantry);

  void toggle(String canonicalName) {
    final next = {...state};
    if (!next.add(canonicalName)) {
      next.remove(canonicalName);
    }
    state = Set.unmodifiable(next);
  }

  void remove(String canonicalName) {
    if (!state.contains(canonicalName)) return;
    state = Set.unmodifiable({...state}..remove(canonicalName));
  }

  void clear() {
    state = const <String>{};
  }
}
