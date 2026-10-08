import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/pages/recommendations_page.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_card.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_results_list.dart';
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
  testWidgets('automatic scrolling reaches all 300 meals with one lazy list', (
    tester,
  ) async {
    final offsets = <int>[];
    final dio = Dio()
      ..transformer = SyncTransformer()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        final offset = (options.data as Map)['offset'] as int;
        offsets.add(offset);
        return MockHttpClientAdapter.jsonResponse(page(offset));
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    tester.view.physicalSize = const Size(390, 844);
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
    expect(find.text('Previous recipes'), findsNothing);
    expect(find.text('Next recipes'), findsNothing);
    expect(find.byType(IndexNavigation), findsNothing);
    final scroll = find.byKey(const ValueKey('meal_scroll'));
    final controller = tester.widget<ListView>(scroll).controller!;
    final listState = tester.state(find.byType(MealResultsList));
    for (
      var attempt = 0;
      attempt < 12 && container.read(recommendationsProvider).hasMore;
      attempt++
    ) {
      controller.jumpTo(controller.position.maxScrollExtent);
      await tester.pumpAndSettle();
      expect(tester.state(find.byType(MealResultsList)), same(listState));
      expect(find.byType(MealCard).evaluate().length, lessThan(12));
    }
    controller.jumpTo(controller.position.maxScrollExtent);
    await tester.pumpAndSettle();
    final meals = container
        .read(recommendationsProvider)
        .response!
        .recommendations;
    expect(meals.map((m) => m.id), List.generate(300, (i) => i + 1));
    expect(offsets, [0, 100, 200]);
    expect(find.byKey(const ValueKey(300)), findsOneWidget);
    final open = find.descendant(
      of: find.byKey(const ValueKey(300)),
      matching: find.text('Cooking Instructions'),
    );
    await tester.ensureVisible(open);
    await tester.tap(open);
    await tester.pumpAndSettle();
    expect(find.text('Meal 300').evaluate().length, greaterThan(0));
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
      await controller.loadMore();
      expect(container.read(recommendationsProvider).isError, isTrue);
      expect(container.read(recommendationsProvider).isLoadingMore, isFalse);
      expect(container.read(recommendationsProvider).response, same(first));
      await controller.loadMore();
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        200,
      );
      await controller.fetchRecommendations(force: true);
      await controller.loadMore();
      expect(offsets, [0, 100, 100, 0, 100]);
    },
  );

  test(
    'late constraint pages and changed catalog revisions never get appended',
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
      final more = controller.loadMore();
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
      expect(container.read(recommendationsProvider).isStale, isTrue);
      container.read(constraintsProvider.notifier).setBudget(100);
      await controller.loadMore(); // cached page is v1; still valid
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        200,
      );
      await controller.loadMore(); // v2 must trigger a refresh warning
      expect(
        container
            .read(recommendationsProvider)
            .response!
            .recommendations
            .length,
        200,
      );
      expect(container.read(recommendationsProvider).isStale, isTrue);
      expect(
        container.read(recommendationsProvider).errorMessage,
        contains('Recipes changed'),
      );
    },
  );
}
