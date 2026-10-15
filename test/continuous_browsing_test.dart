import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/pages/recommendations_page.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_card.dart';
import 'package:cravewise/shared/widgets/index_navigation.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';
import 'ux_navigation_cooking_test.dart' show mealResults;

Map<String, dynamic> page(
  int offset, {
  String revision = 'v1',
  int count = 300,
}) {
  final data = mealResults(count);
  data['catalog_revision'] = revision;
  data['recommendations'] = (data['recommendations'] as List)
      .skip(offset)
      .take(100)
      .toList();
  return data;
}

void main() {
  test(
    'all 1003 ranked IDs are reachable once across 201 five-card pages',
    () async {
      final offsets = <int>[];
      final dio = Dio()
        ..transformer = SyncTransformer()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          final offset = (options.data as Map)['offset'] as int;
          offsets.add(offset);
          return MockHttpClientAdapter.jsonResponse(page(offset, count: 1003));
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();
      final reached = <int>[];
      for (var n = 1; n <= 201; n++) {
        await controller.goToPage(n);
        final state = container.read(recommendationsProvider);
        expect(state.visiblePage, n);
        expect(state.visibleMeals, hasLength(n == 201 ? 3 : 5));
        reached.addAll(state.visibleMeals.map((meal) => meal.id));
      }
      expect(reached, List.generate(1003, (i) => i + 1));
      expect(offsets, List.generate(11, (i) => i * 100));
    },
  );

  testWidgets('five-card pages reach all 303 ranked recipes with one pager', (
    tester,
  ) async {
    final offsets = <int>[];
    final dio = Dio()
      ..transformer = SyncTransformer()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        final offset = (options.data as Map)['offset'] as int;
        offsets.add(offset);
        return MockHttpClientAdapter.jsonResponse(page(offset, count: 303));
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    tester.view.physicalSize = const Size(320, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const MaterialApp(home: RecommendationsPage()),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(IndexNavigation), findsOneWidget);
    final controller = container.read(recommendationsProvider.notifier);
    final reached = <int>[];
    for (var n = 1; n <= 61; n++) {
      await tester.runAsync(() => controller.goToPage(n));
      await tester.pumpAndSettle();
      final state = container.read(recommendationsProvider);
      expect(state.visibleMeals.length, lessThanOrEqualTo(5));
      reached.addAll(state.visibleMeals.map((meal) => meal.id));
      expect(find.byType(MealCard).evaluate().length, lessThanOrEqualTo(5));
      expect(tester.takeException(), isNull);
    }
    expect(reached, List.generate(303, (i) => i + 1));
    expect(offsets, [0, 100, 200, 300]);
    final scroll = find.byKey(const ValueKey('meal_scroll'));
    final scrollController = tester.widget<ListView>(scroll).controller!;
    scrollController.jumpTo(scrollController.position.maxScrollExtent);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey(303)), findsOneWidget);
    final open = find.descendant(
      of: find.byKey(const ValueKey(303)),
      matching: find.text('Cooking Instructions'),
    );
    await tester.ensureVisible(open);
    await tester.tap(open);
    await tester.pumpAndSettle();
    expect(find.text('Meal 303').evaluate().length, greaterThan(0));
    expect(tester.takeException(), isNull);
  });

  test(
    'failed page retries the same offset and refresh invalidates suffix caches',
    () async {
      final offsets = <int>[];
      var fail = true;
      final dio = Dio()
        ..transformer = SyncTransformer()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          final offset = (options.data as Map)['offset'] as int;
          offsets.add(offset);
          if (offset == 100 && fail) {
            fail = false;
            return MockHttpClientAdapter.jsonResponse({
              'detail': 'Unavailable',
            }, statusCode: 503);
          }
          return MockHttpClientAdapter.jsonResponse(page(offset));
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();
      final first = container.read(recommendationsProvider).response;
      await controller.goToPage(21);
      expect(container.read(recommendationsProvider).isError, isTrue);
      expect(container.read(recommendationsProvider).isLoadingMore, isFalse);
      expect(container.read(recommendationsProvider).response, same(first));
      await controller.goToPage(21);
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        100,
      );
      await controller.fetchRecommendations(force: true);
      await controller.goToPage(21);
      expect(offsets, [0, 100, 100, 0, 100]);
    },
  );

  test(
    'late constraint pages and changed catalog revisions never replace results',
    () async {
      final pending = Completer<ResponseBody>();
      var calls = 0;
      final dio = Dio()
        ..transformer = SyncTransformer()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          final offset = (options.data as Map)['offset'] as int;
          if (++calls == 2) return pending.future;
          return MockHttpClientAdapter.jsonResponse(
            page(offset, revision: calls > 2 ? 'v2' : 'v1'),
          );
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      await controller.fetchRecommendations();
      final first = container.read(recommendationsProvider).response;
      final more = controller.goToPage(21);
      await Future<void>.delayed(Duration.zero);
      container.read(constraintsProvider.notifier).setBudget(200);
      pending.complete(MockHttpClientAdapter.jsonResponse(page(100)));
      await more;
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        100,
      );
      expect(container.read(recommendationsProvider).response, same(first));
      expect(container.read(recommendationsProvider).pageOffset, 0);
      expect(container.read(recommendationsProvider).visiblePage, 1);
      expect(container.read(recommendationsProvider).isStale, isTrue);
      container.read(constraintsProvider.notifier).setBudget(100);
      await controller.goToPage(21); // cached page is v1; still valid
      expect(
        container
            .read(recommendationsProvider)
            .visibleMeals
            .map((meal) => meal.id),
        [101, 102, 103, 104, 105],
      );
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        100,
      );
      await controller.goToPage(41); // v2 must trigger a refresh warning
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        100,
      );
      expect(container.read(recommendationsProvider).isStale, isTrue);
      expect(
        container.read(recommendationsProvider).errorMessage,
        contains('Recipes changed'),
      );
    },
  );
}
