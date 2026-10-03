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
      expect(meal.formattedCost, 'NT\$0.00');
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

      expect(find.text('Feasible meals'), findsOneWidget);
      expect(find.text('Rice egg congee'), findsOneWidget);
      expect(find.text('1 feasible'), findsOneWidget);
      expect(find.text('NT\$1.44 additional'), findsOneWidget);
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
