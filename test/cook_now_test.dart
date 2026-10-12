import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/auth/models/customer_preferences.dart';
import 'package:cravewise/modules/constraints/models/meal_constraints.dart';
import 'package:cravewise/modules/constraints/pages/constraints_page.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/models/cooking_instructions.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'test_helpers.dart';

void main() {
  test(
    'saved preference contract stays compatible; cook-now is a search control',
    () {
      final old = {
        'pantry': ['rice'],
        'budget': 0,
        'restrictions': <String>[],
      };
      final preferences = CustomerPreferences.fromJson(old, {'rice'});
      expect(preferences.constraints.cookNow, isFalse);
      final updated = CustomerPreferences(
        pantry: preferences.pantry,
        constraints: preferences.constraints.copyWith(cookNow: true),
      );
      expect(updated.toJson(), old);
    },
  );
  test(
    'cook-now changes request/cache identity independently of budget and scope',
    () async {
      final requests = <Map>[];
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          requests.add(Map.of(options.data as Map));
          return MockHttpClientAdapter.jsonResponse(
            mockRecommendationResponseJson,
          );
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(constraintsProvider.notifier);
      controller.setNoLimit();
      controller.setRecipeScope('breakfast');
      controller.toggleRestriction('egg');
      final recommendations = container.read(recommendationsProvider.notifier);
      await recommendations.fetchRecommendations();
      controller.setCookNow(true);
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await recommendations.fetchRecommendations();
      controller.setCookNow(false);
      await recommendations.fetchRecommendations();
      expect(requests.map((r) => r['cook_now']), [false, true]);
      expect(
        requests.every(
          (r) =>
              r['budget'] == null &&
              r['recipe_scope'] == 'breakfast' &&
              (r['restrictions'] as List).contains('egg'),
        ),
        isTrue,
      );
      expect(const MealConstraints().cookNow, isFalse);
      expect(
        const MealConstraints(restrictions: {'egg', 'dairy'}).hashCode,
        const MealConstraints(restrictions: {'dairy', 'egg'}).hashCode,
      );
    },
  );

  testWidgets(
    'cook-now toggle works with No limit without promising quantities',
    (tester) async {
      final container = ProviderContainer();
      addTearDown(container.dispose);
      await tester.pumpWidget(
        UncontrolledProviderScope(
          container: container,
          child: MaterialApp(
            theme: AppTheme.light,
            home: const ConstraintsPage(),
          ),
        ),
      );
      await tester.ensureVisible(find.text('Cook with what I have'));
      await tester.tap(find.text('Cook with what I have'));
      await tester.pumpAndSettle();
      expect(container.read(constraintsProvider).cookNow, isTrue);
      container.read(constraintsProvider.notifier).setNoLimit();
      expect(container.read(constraintsProvider).cookNow, isTrue);
      expect(find.textContaining('Check that you have enough'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  test('advisory related forms parse additively with older API responses', () {
    expect(
      PantryIngredient.fromJson({'id': 1, 'name': 'tomato'}).relatedForms,
      isEmpty,
    );
    expect(
      PantryIngredient.fromJson({
        'id': 1,
        'name': 'tomato',
        'related_forms': ['canned tomato'],
      }).name,
      'tomato',
    );
    final item = RecipeIngredientItem.fromJson({
      'name': 'garlic',
      'related_forms': ['garlic powder'],
    });
    expect(item.relatedForms, ['garlic powder']);
    expect(item.name, 'garlic');
    expect(
      RecipeMissingIngredientItem.fromJson({'name': 'garlic'}).relatedForms,
      isEmpty,
    );
  });

  test(
    'casserole has three verbatim actions, qualifications remain attached',
    () {
      const source =
          'Cook onion in oil in a saucepan until lightly browned. Add uncooked rice, drained green beans, tomatoes and water. Bring to a boil, cover, and cook over low heat for 10 minutes.';
      final blocks = formatCookingInstructions(source);
      expect(blocks.map((b) => b.number), [1, 2, 3]);
      expect(blocks.map((b) => b.text).join(' '), source);
      expect(
        formatCookingInstructions(
          'Heat to 180°C. Do not open while hot. Cool before serving.',
        ).first.text,
        'Heat to 180°C. Do not open while hot.',
      );
      expect(
        formatCookingInstructions(
          'This is a serving suggestion. Add as desired.',
        ).single.kind,
        InstructionKind.paragraph,
      );
    },
  );
}
