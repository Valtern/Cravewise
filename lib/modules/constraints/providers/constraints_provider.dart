import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/meal_constraints.dart';

const restrictionOptions = [
  'Vegetarian',
  'Dairy-free',
  'Gluten-free',
  'Nut-free',
];

final constraintsProvider =
    StateNotifierProvider<ConstraintsController, MealConstraints>(
      (ref) => ConstraintsController(),
    );

class ConstraintsController extends StateNotifier<MealConstraints> {
  ConstraintsController()
    : super(const MealConstraints(budget: 20, restrictions: {}));

  void setBudget(int budget) {
    state = MealConstraints(budget: budget, restrictions: state.restrictions);
  }

  void toggleRestriction(String restriction) {
    final next = {...state.restrictions};
    if (!next.add(restriction)) next.remove(restriction);
    state = MealConstraints(
      budget: state.budget,
      restrictions: Set.unmodifiable(next),
    );
  }
}
