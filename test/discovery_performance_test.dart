import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instructions_sheet.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_card.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_results_list.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'catalog_evidence_test.dart' show reviewedMeal;

void main() {
  testWidgets('oversized input cannot render more than five cards', (
    tester,
  ) async {
    final meal = MealRecommendation.fromJson(reviewedMeal());
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: AppTheme.light,
          home: Scaffold(
            body: MealResultsList(height: 440, meals: List.filled(500, meal)),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(MealCard).evaluate().length, lessThanOrEqualTo(5));
    await tester.fling(
      find.byKey(const ValueKey('meal_scroll')),
      const Offset(0, -1500),
      2000,
    );
    await tester.pumpAndSettle();
    expect(find.byType(MealCard).evaluate().length, lessThanOrEqualTo(5));
    expect(tester.takeException(), isNull);
  });

  testWidgets('opening a long recipe defers offscreen instructions', (
    tester,
  ) async {
    final data = reviewedMeal();
    data['instructions'] = List.generate(
      600,
      (i) =>
          'Step $i: Stir the prepared ingredients carefully, then continue cooking.',
    ).join('\n');
    data['missing_ingredients'] = List.generate(
      20,
      (i) => <String, dynamic>{
        ...Map<String, dynamic>.from(
          (data['missing_ingredients'] as List).first as Map,
        ),
        'name': 'ingredient $i',
      },
    );
    final clock = Stopwatch()..start();
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: AppTheme.light,
          home: Scaffold(
            body: CookingInstructionsSheet(
              meal: MealRecommendation.fromJson(data),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    clock.stop();
    // A structural guard, not a hardware-dependent CI timing threshold.
    // ignore: avoid_print
    print(
      'DISCOVERY_COOKING opening_ms=${clock.elapsedMilliseconds} selectable=${find.byType(SelectableText).evaluate().length} text_widgets=${find.byType(Text).evaluate().length}',
    );
    expect(find.byType(SelectableText).evaluate().length, 0);
    expect(tester.takeException(), isNull);
  });
}
