import 'dart:convert';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/services/recommendations_service.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  group('RecommendationResponse models', () {
    test(
      'approximate costs retain authored measures and expose modeled quantity',
      () {
        final meal = MealRecommendation.fromJson({
          'estimated_additional_cost': '12',
          'cost_is_approximate': true,
          'missing_ingredients': [
            {
              'name': 'plain flour',
              'quantity': null,
              'unit': 'g',
              'source_measure': '1 cup flour',
              'estimated_cost': '12',
              'quantity_estimate': {'quantity': '149.740', 'unit': 'g'},
            },
          ],
        });
        expect(meal.formattedCost, 'Approx. NT\$12');
        expect(meal.missingIngredients.single.amountLabel, '1 cup flour');
        expect(
          meal.missingIngredients.single.quantityEstimateLabel,
          'Cost uses approx. 149.740 g',
        );
      },
    );
    test('unknown total and authored missing measure never become free', () {
      final meal = MealRecommendation.fromJson({
        'estimated_additional_cost': null,
        'missing_ingredients': [
          {
            'name': 'butter',
            'quantity': null,
            'unit': 'g',
            'source_measure': 'a knob',
            'estimated_cost': null,
            'pricing': null,
          },
        ],
      });
      expect(meal.additionalCostValue, isNull);
      expect(meal.formattedCost, 'Cost unavailable');
      expect(meal.missingIngredients.single.formattedCost, 'Cost unavailable');
      expect(meal.missingIngredients.single.amountLabel, 'a knob');
    });
    test('whole TWD removes zero cents and preserves backend line sums', () {
      final response = RecommendationResponse.fromJson({
        'currency': 'TWD',
        'total_feasible': 1,
        'recommendations': [
          {
            'estimated_additional_cost': '24',
            'missing_ingredients': [
              {'name': 'rice', 'estimated_cost': '11'},
              {'name': 'oil', 'estimated_cost': '8.00'},
              {'name': 'egg', 'estimated_cost': 5},
            ],
          },
        ],
      });
      final meal = response.recommendations.single;
      expect(meal.formattedCost, 'NT\$24');
      expect(meal.missingIngredients.map((i) => i.formattedCost), [
        'NT\$11',
        'NT\$8',
        'NT\$5',
      ]);
      expect(
        meal.missingIngredients.fold<double>(
          0,
          (sum, i) => sum + double.parse(i.estimatedCost!),
        ),
        meal.additionalCostValue,
      );
      // Existing cached cent-based responses must retain their original arithmetic.
      expect(formatEstimatedTwd('11.01'), 'NT\$11.01');
    });

    test('deserializes JSON response with decimal money strings', () {
      final response = RecommendationResponse.fromJson(
        mockRecommendationResponseJson,
      );

      expect(response.currency, 'TWD');
      expect(response.totalFeasible, 1);
      expect(response.recommendations.length, 1);

      final meal = response.recommendations.first;
      expect(meal.id, 70);
      expect(meal.name, 'Rice egg congee');
      expect(meal.prepMinutes, 35);
      expect(meal.servings, 2);
      expect(meal.cuisine, 'Chinese inspired');
      expect(meal.estimatedAdditionalCost, '1.44');
      expect(meal.formattedCost, 'NT\$1.44');
      expect(meal.coveredIngredients.length, 2);
      expect(meal.coveredIngredients.first.displayName, 'Egg');
      expect(meal.missingIngredients.length, 2);
      expect(meal.missingIngredients.first.displayName, 'Ginger');
      expect(meal.missingIngredients.first.formattedCost, 'NT\$1.40');
    });

    test('handles zero additional cost formatted display', () {
      final meal = MealRecommendation.fromJson({
        'id': 1,
        'name': 'Pantry Bowl',
        'prep_minutes': 10,
        'servings': 1,
        'cuisine': 'Quick',
        'tags': <String>[],
        'covered_ingredients': <Map<String, dynamic>>[],
        'missing_ingredients': <Map<String, dynamic>>[],
        'estimated_additional_cost': '0.00',
      });

      expect(meal.additionalCostValue, 0.0);
      expect(meal.formattedCost, 'NT\$0');
    });
  });

  group('RecommendationsService', () {
    test('sends canonical parameters in POST request body', () async {
      Map<String, dynamic>? capturedBody;
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        expect(options.path, '/api/v1/recommendations');
        expect(options.method, 'POST');
        capturedBody = options.data is String
            ? jsonDecode(options.data as String) as Map<String, dynamic>
            : options.data as Map<String, dynamic>;
        return MockHttpClientAdapter.jsonResponse(
          mockRecommendationResponseJson,
        );
      });

      final service = RecommendationsService(dio);
      final response = await service.getRecommendations(
        budget: 100,
        availableIngredients: ['rice', 'egg', 'onion'],
        restrictions: ['pork', 'vegetarian'],
      );

      expect(response.totalFeasible, 1);
      expect(capturedBody, isNotNull);
      expect(capturedBody!['budget'], 100);
      expect(capturedBody!['currency'], 'TWD');
      expect(capturedBody!['available_ingredients'], ['rice', 'egg', 'onion']);
      expect(capturedBody!['restrictions'], ['pork', 'vegetarian']);
      expect(capturedBody!['limit'], 100);
    });
  });

  group('RecommendationsController & State', () {
    test(
      'fetches recommendations and marks state as stale when inputs change',
      () async {
        final dio = Dio();
        dio.httpClientAdapter = MockHttpClientAdapter((options) async {
          return MockHttpClientAdapter.jsonResponse(
            mockRecommendationResponseJson,
          );
        });

        final container = ProviderContainer(
          overrides: [dioProvider.overrideWithValue(dio)],
        );
        addTearDown(container.dispose);

        final controller = container.read(recommendationsProvider.notifier);
        await controller.fetchRecommendations();

        final state = container.read(recommendationsProvider);
        expect(state.isSuccess, isTrue);
        expect(state.isStale, isFalse);
        expect(state.response?.totalFeasible, 1);

        // Now update pantry -> state should automatically become stale
        container.read(pantryProvider.notifier).toggle('tomato');
        final staleState = container.read(recommendationsProvider);
        expect(staleState.isStale, isTrue);
      },
    );

    test('handles 429 rate limit with Retry-After cooldown', () async {
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        return MockHttpClientAdapter.jsonResponse(
          {'detail': 'Too many requests'},
          statusCode: 429,
          headers: {
            'retry-after': ['30'],
          },
        );
      });

      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);

      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();

      final state = container.read(recommendationsProvider);
      expect(state.isError, isTrue);
      expect(state.isRateLimited, isTrue);
      expect(state.retryAfterSeconds, 30);
      expect(state.errorMessage, contains('30 seconds'));
    });
  });

  group('RecommendationsPage widget', () {
    testWidgets('renders loading state, settles with recommendation cards', (
      tester,
    ) async {
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        return MockHttpClientAdapter.jsonResponse(
          mockRecommendationResponseJson,
        );
      });

      await tester.pumpWidget(
        ProviderScope(
          overrides: [dioProvider.overrideWithValue(dio)],
          child: MaterialApp(
            theme: AppTheme.light,
            initialRoute: AppRoutes.recommendations,
            onGenerateRoute: (settings) =>
                AppRoutes.onGenerateRoute(settings, authenticated: true),
          ),
        ),
      );

      // Settle frame
      await tester.pump();
      await tester.pumpAndSettle();

      expect(find.text('Meals for you'), findsOneWidget);
      expect(find.text('Rice egg congee'), findsOneWidget);
      expect(find.text('1 within budget'), findsOneWidget);
      expect(find.text('NT\$1.44 estimated additional'), findsOneWidget);
      expect(find.text('35 min'), findsOneWidget);
    });

    testWidgets('renders empty state when zero meals are feasible', (
      tester,
    ) async {
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        return MockHttpClientAdapter.jsonResponse({
          'currency': 'TWD',
          'total_feasible': 0,
          'recommendations': [],
        });
      });

      await tester.pumpWidget(
        ProviderScope(
          overrides: [dioProvider.overrideWithValue(dio)],
          child: MaterialApp(
            theme: AppTheme.light,
            initialRoute: AppRoutes.recommendations,
            onGenerateRoute: (settings) =>
                AppRoutes.onGenerateRoute(settings, authenticated: true),
          ),
        ),
      );

      await tester.pump();
      await tester.pumpAndSettle();

      expect(find.text('No matching meals found'), findsOneWidget);
      expect(find.text('Ways to find meals:'), findsOneWidget);
      expect(find.text('Edit pantry'), findsOneWidget);
      expect(find.text('Adjust budget'), findsOneWidget);
    });
  });
}
