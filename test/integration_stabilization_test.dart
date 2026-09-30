import 'dart:async';
import 'dart:convert';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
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
  testWidgets('429 cooldown wakes retry and refresh without interaction', (
    tester,
  ) async {
    var calls = 0;
    final dio = Dio();
    dio.httpClientAdapter = MockHttpClientAdapter((_) async {
      calls++;
      return MockHttpClientAdapter.jsonResponse(
        {'detail': 'Too many requests'},
        statusCode: 429,
        headers: {
          'retry-after': ['2'],
        },
      );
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
    final retry = find.ancestor(
      of: find.text('Try again'),
      matching: find.byWidgetPredicate((widget) => widget is FilledButton),
    );
    final refresh = find.byWidgetPredicate(
      (widget) =>
          widget is IconButton && widget.tooltip == 'Refresh recommendations',
    );
    expect(container.read(recommendationsProvider).isRateLimited, isTrue);
    expect(tester.widget<FilledButton>(retry).onPressed, isNull);
    expect(tester.widget<IconButton>(refresh).onPressed, isNull);
    await container
        .read(recommendationsProvider.notifier)
        .fetchRecommendations();
    expect(calls, 1);

    // Widget test time advances timers without sleeping or touching the UI.
    await tester.pump(const Duration(seconds: 3));
    await tester.pumpAndSettle();
    expect(container.read(recommendationsProvider).isRateLimited, isFalse);
    expect(tester.widget<FilledButton>(retry).onPressed, isNotNull);
    expect(tester.widget<IconButton>(refresh).onPressed, isNotNull);
    expect(find.textContaining('Cooldown active:'), findsNothing);
    expect(calls, 1); // Expiry enables retry; it never submits a request.
  });

  for (final input in ['restrictions', 'pantry', 'budget']) {
    test('pending response is stale when $input changes', () async {
      final pending = Completer<ResponseBody>();
      final started = Completer<void>();
      Map<String, dynamic>? payload;
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) {
        payload = options.data is String
            ? jsonDecode(options.data as String) as Map<String, dynamic>
            : options.data as Map<String, dynamic>;
        started.complete();
        return pending.future;
      });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      container.read(pantryProvider.notifier).toggle('rice');
      final controller = container.read(recommendationsProvider.notifier);
      final request = controller.fetchRecommendations();
      await started.future;
      expect(payload!['available_ingredients'], ['rice']);
      expect(payload!['restrictions'], isEmpty);
      expect(payload!['budget'], 100);
      switch (input) {
        case 'restrictions':
          container
              .read(constraintsProvider.notifier)
              .toggleRestriction('vegan');
        case 'pantry':
          container.read(pantryProvider.notifier).toggle('egg');
        case 'budget':
          container.read(constraintsProvider.notifier).setBudget(0);
      }
      pending.complete(
        MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
      );
      await request;
      expect(container.read(recommendationsProvider).isSuccess, isTrue);
      expect(container.read(recommendationsProvider).isStale, isTrue);
    });
  }

  testWidgets('late results visibly require refresh without another request', (
    tester,
  ) async {
    var calls = 0;
    final pending = Completer<ResponseBody>();
    final dio = Dio();
    dio.httpClientAdapter = MockHttpClientAdapter((_) {
      calls++;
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
    await tester.pump();
    expect(container.read(recommendationsProvider).isLoading, isTrue);
    container.read(constraintsProvider.notifier).toggleRestriction('vegan');
    pending.complete(
      MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
    );
    await tester.pumpAndSettle();
    expect(
      find.text(
        'Your pantry or needs have changed. Refresh to update results.',
      ),
      findsOneWidget,
    );
    expect(find.text('Update now'), findsOneWidget);
    expect(calls, 1);
    expect(tester.takeException(), isNull);
  });

  testWidgets('delayed cards enter separately and keep progress on rebuild', (
    tester,
  ) async {
    final meal = RecommendationResponse.fromJson(
      mockRecommendationResponseJson,
    ).recommendations.first;
    Widget cards() => MaterialApp(
      theme: AppTheme.light,
      home: Scaffold(
        body: ListView(
          children: [
            MealCard(key: const ValueKey('first'), meal: meal, number: 1),
            MealCard(
              key: const ValueKey('later'),
              meal: meal,
              number: 2,
              animationDelay: const Duration(milliseconds: 200),
            ),
          ],
        ),
      ),
    );
    double opacity(String key) => tester
        .widget<Opacity>(
          find
              .descendant(
                of: find.byKey(ValueKey(key)),
                matching: find.byType(Opacity),
              )
              .first,
        )
        .opacity;
    await tester.pumpWidget(cards());
    await tester.pump(const Duration(milliseconds: 100));
    expect(opacity('first'), greaterThan(0));
    expect(opacity('later'), 0);
    await tester.pumpAndSettle();
    expect(opacity('first'), 1);
    expect(opacity('later'), 1);
    await tester.pumpWidget(cards());
    expect(opacity('first'), 1);
    expect(opacity('later'), 1);
    await tester.pumpWidget(const SizedBox.shrink());
    expect(tester.takeException(), isNull);
  });

  testWidgets('pantry chips animate in and remain until their exit finishes', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(500, 1000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    var calls = 0;
    final dio = Dio();
    dio.httpClientAdapter = MockHttpClientAdapter((_) async {
      calls++;
      return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
    });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: MaterialApp(theme: AppTheme.light, home: const PantryPage()),
      ),
    );
    await tester.pumpAndSettle();
    final controller = container.read(pantryProvider.notifier);
    final chip = find.byKey(const ValueKey('chip_rice'));
    final transition = find.byKey(const ValueKey('chip_transition_rice'));
    double opacity() => tester
        .widget<Opacity>(
          find.descendant(of: transition, matching: find.byType(Opacity)).first,
        )
        .opacity;
    controller.toggle('rice');
    await tester.pump();
    expect(chip, findsOneWidget);
    expect(opacity(), 0);
    await tester.pump(const Duration(milliseconds: 80));
    expect(opacity(), allOf(greaterThan(0), lessThan(1)));
    await tester.pumpAndSettle();
    expect(opacity(), 1);
    controller.remove('rice');
    expect(container.read(pantryProvider), isEmpty);
    await tester.pump();
    expect(chip, findsOneWidget);
    await tester.pump(const Duration(milliseconds: 80));
    expect(opacity(), allOf(greaterThan(0), lessThan(1)));
    await tester.pumpAndSettle();
    expect(chip, findsNothing);
    expect(find.textContaining('Your pantry is empty.'), findsOneWidget);
    expect(calls, 1);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'rapid chip re-add and navigation do not lose selection or leak',
    (tester) async {
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter(
        (_) async => MockHttpClientAdapter.jsonResponse(mockIngredientsJson),
      );
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await tester.pumpWidget(
        UncontrolledProviderScope(
          container: container,
          child: MaterialApp(theme: AppTheme.light, home: const PantryPage()),
        ),
      );
      await tester.pumpAndSettle();
      final pantry = container.read(pantryProvider.notifier);
      pantry.toggle('egg');
      await tester.pumpAndSettle();
      pantry.remove('egg');
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 80));
      pantry.toggle('egg');
      await tester.pumpAndSettle();
      expect(container.read(pantryProvider), {'egg'});
      expect(find.byKey(const ValueKey('chip_egg')), findsOneWidget);
      pantry.remove('egg');
      await tester.pump();
      await tester.pumpWidget(const SizedBox.shrink());
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('disposing a cooldown controller cancels its timer', (
    tester,
  ) async {
    final dio = Dio();
    dio.httpClientAdapter = MockHttpClientAdapter(
      (_) async => MockHttpClientAdapter.jsonResponse(
        {'detail': 'Too many requests'},
        statusCode: 429,
        headers: {
          'retry-after': ['30'],
        },
      ),
    );
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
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
    expect(container.read(recommendationsProvider).isRateLimited, isTrue);
    await tester.pumpWidget(const SizedBox.shrink());
    container.dispose();
    await tester.pump(const Duration(seconds: 31));
    expect(tester.takeException(), isNull);
  });

  test('late response after controller disposal is ignored safely', () async {
    final pending = Completer<ResponseBody>();
    final started = Completer<void>();
    final dio = Dio();
    dio.httpClientAdapter = MockHttpClientAdapter((_) {
      started.complete();
      return pending.future;
    });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    final request = container
        .read(recommendationsProvider.notifier)
        .fetchRecommendations();
    await started.future;
    container.dispose();
    pending.complete(
      MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
    );
    await expectLater(request, completes);
  });
}
