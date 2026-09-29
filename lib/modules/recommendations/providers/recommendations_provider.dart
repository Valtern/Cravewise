import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/meal.dart';
import '../services/mock_meal_source.dart';

final mealSourceProvider = Provider<MockMealSource>((ref) => MockMealSource());

final recommendationsProvider = FutureProvider<List<Meal>>(
  (ref) => ref.watch(mealSourceProvider).loadMeals(),
);
