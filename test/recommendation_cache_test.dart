import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/models/meal_constraints.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/pages/recommendations_page.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_card.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  test(
    'No limit has its own cache identity and switching back reuses numeric results',
    () async {
      final budgets = <dynamic>[];
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          budgets.add((options.data as Map)['budget']);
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
      container.read(constraintsProvider.notifier).setNoLimit();
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await controller.fetchRecommendations();
      container.read(constraintsProvider.notifier).setBudget(100);
      await controller.fetchRecommendations();
      expect(budgets, [100, null]);
    },
  );
  test('a failed unique request is retried instead of cached', () async {
    var calls = 0;
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((_) async {
        return MockHttpClientAdapter.jsonResponse(
          ++calls == 1
              ? {'detail': 'Unavailable'}
              : mockRecommendationResponseJson,
          statusCode: calls == 1 ? 503 : 200,
        );
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    final controller = container.read(recommendationsProvider.notifier);
    await controller.fetchRecommendations();
    expect(container.read(recommendationsProvider).isError, isTrue);
    await controller.fetchRecommendations();
    expect(container.read(recommendationsProvider).isSuccess, isTrue);
    await controller.fetchRecommendations();
    expect(calls, 2);
  });

  test(
    'canonical ordering hits immediately; changed inputs and force fetch',
    () async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((_) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse(
            mockRecommendationResponseJson,
          );
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final pantry = container.read(pantryProvider.notifier);
      final constraints = container.read(constraintsProvider.notifier);
      pantry.toggle('rice');
      pantry.toggle('egg');
      constraints.restore(const MealConstraints(restrictions: {'pork', 'soy'}));
      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();
      final original = container.read(recommendationsProvider).response;
      pantry.toggle('rice');
      pantry.toggle('rice'); // same set, different insertion order
      constraints.restore(const MealConstraints(restrictions: {'soy', 'pork'}));
      final displayed = container.read(recommendationsProvider);
      final cached = controller.fetchRecommendations();
      expect(container.read(recommendationsProvider), same(displayed));
      expect(container.read(recommendationsProvider).response, same(original));
      expect(container.read(recommendationsProvider).isLoading, isFalse);
      expect(container.read(recommendationsProvider).isStale, isFalse);
      await cached;
      expect(calls, 1);
      constraints.setBudget(200);
      await controller.fetchRecommendations();
      pantry.toggle('onion');
      await controller.fetchRecommendations();
      constraints.toggleRestriction('egg');
      await controller.fetchRecommendations();
      expect(calls, 4);
      await controller.fetchRecommendations(force: true);
      expect(calls, 5);
      await controller.fetchRecommendations();
      expect(calls, 5);
    },
  );

  test(
    'LRU holds eight entries; five-minute expiry and invalidation fetch',
    () async {
      var calls = 0;
      var now = DateTime(2026, 10, 5);
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((_) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse(
            mockRecommendationResponseJson,
          );
        });
      final container = ProviderContainer(
        overrides: [
          dioProvider.overrideWithValue(dio),
          recommendationsProvider.overrideWith(
            (ref) => RecommendationsController(ref, now: () => now),
          ),
        ],
      );
      addTearDown(container.dispose);
      final constraints = container.read(constraintsProvider.notifier);
      var controller = container.read(recommendationsProvider.notifier);
      for (var budget = 0; budget < 8; budget++) {
        constraints.setBudget(budget);
        await controller.fetchRecommendations();
      }
      constraints.setBudget(0);
      await controller
          .fetchRecommendations(); // move oldest to most recently used
      constraints.setBudget(8);
      await controller.fetchRecommendations();
      constraints.setBudget(0);
      await controller.fetchRecommendations();
      expect(calls, 9);
      constraints.setBudget(
        1,
      ); // evicted, despite budget 0 being older initially
      await controller.fetchRecommendations();
      expect(calls, 10);
      now = now.add(const Duration(minutes: 5));
      await controller.fetchRecommendations();
      expect(calls, 11);
      container.invalidate(
        recommendationsProvider,
      ); // logout uses this same reset
      controller = container.read(recommendationsProvider.notifier);
      expect(container.read(recommendationsProvider).response, isNull);
      await controller.fetchRecommendations();
      expect(calls, 12);
    },
  );

  test(
    'errors are not cached; cached reads preserve a forced refresh cooldown',
    () async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((_) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse(
            calls == 2
                ? {'detail': 'Too many requests'}
                : mockRecommendationResponseJson,
            statusCode: calls == 2 ? 429 : 200,
            headers: calls == 2
                ? {
                    'retry-after': ['30'],
                  }
                : {},
          );
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();
      final original = container.read(recommendationsProvider).response;
      await controller.fetchRecommendations(force: true);
      expect(container.read(recommendationsProvider).isRateLimited, isTrue);
      expect(container.read(recommendationsProvider).response, same(original));
      await controller.fetchRecommendations();
      expect(container.read(recommendationsProvider).isSuccess, isTrue);
      expect(container.read(recommendationsProvider).isRateLimited, isTrue);
      container.read(constraintsProvider.notifier).setBudget(200);
      await controller.fetchRecommendations();
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await controller.fetchRecommendations(force: true);
      expect(calls, 2);
    },
  );

  testWidgets('refresh and failure keep existing meals and expansion visible', (
    tester,
  ) async {
    var calls = 0;
    final pending = Completer<ResponseBody>();
    final started = Completer<void>();
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((_) {
        if (++calls == 1) {
          return Future.value(
            MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
          );
        }
        started.complete();
        return pending.future;
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: MaterialApp(
          theme: AppTheme.light,
          home: const RecommendationsPage(),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Uses 2 from your pantry'));
    await tester.tap(find.text('Uses 2 from your pantry'));
    await tester.pumpAndSettle();
    final cardState = tester.state(find.byType(MealCard));
    final refresh = container
        .read(recommendationsProvider.notifier)
        .fetchRecommendations(force: true);
    // The mock adapter starts during the next microtask/frame in a widget test.
    await tester.pump(const Duration(milliseconds: 10));
    expect(started.isCompleted, isTrue);
    await tester.pump();
    expect(find.byType(MealCard), findsOneWidget);
    expect(tester.state(find.byType(MealCard)), same(cardState));
    expect(find.text('Refreshing meals...'), findsOneWidget);
    expect(find.byKey(const ValueKey('rec_loading')), findsNothing);
    pending.complete(
      MockHttpClientAdapter.jsonResponse({
        'detail': 'Unavailable',
      }, statusCode: 503),
    );
    await tester.pumpAndSettle();
    await refresh;
    expect(find.text('Hide pantry ingredients'), findsOneWidget);
    expect(find.byType(MealCard), findsOneWidget);
    expect(find.byKey(const ValueKey('rec_error')), findsNothing);
    expect(container.read(recommendationsProvider).isError, isTrue);
  });
}
