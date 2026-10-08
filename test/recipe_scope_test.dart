import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/pages/constraints_page.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  test(
    'category has a separate cache identity and preserves hard constraints',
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
      final constraints = container.read(constraintsProvider.notifier);
      constraints.setBudget(0);
      constraints.toggleRestriction('egg');
      final meals = container.read(recommendationsProvider.notifier);
      await meals.fetchRecommendations();
      constraints.setRecipeScope('dessert');
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await meals.fetchRecommendations();
      constraints.setRecipeScope('meals');
      await meals.fetchRecommendations();
      expect(requests.map((r) => r['recipe_scope']), ['meals', 'dessert']);
      expect(
        requests.every(
          (r) =>
              r['budget'] == 0 && (r['restrictions'] as List).contains('egg'),
        ),
        isTrue,
      );
    },
  );

  for (final width in [320.0, 430.0]) {
    testWidgets('budget chips and slider alignment at $width with large text', (
      tester,
    ) async {
      tester.view.physicalSize = Size(width, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        ProviderScope(
          child: MaterialApp(
            theme: AppTheme.light,
            builder: (context, child) => MediaQuery(
              data: MediaQuery.of(
                context,
              ).copyWith(textScaler: TextScaler.linear(1.8)),
              child: child!,
            ),
            home: const ConstraintsPage(),
          ),
        ),
      );
      expect(tester.takeException(), isNull);
      final chips = tester
          .widgetList<ChoiceChip>(find.byType(ChoiceChip))
          .toList();
      expect(chips.length, 6);
      for (final chip in chips) {
        expect(chip.showCheckmark, isFalse);
        expect(
          (chip.shape as RoundedRectangleBorder).borderRadius,
          BorderRadius.circular(5),
        );
      }
      final slider = tester.getRect(find.byType(Slider));
      final start = tester.getRect(find.text('0'));
      final end = tester.getRect(find.text('1,000'));
      expect(start.left, closeTo(slider.left + 24, 0.1));
      expect(end.right, closeTo(slider.right - 24, 0.1));
      expect(start.top, closeTo(slider.bottom - 6, 0.1));
      await tester.ensureVisible(find.text('No limit'));
      await tester.tap(find.text('No limit'));
      await tester.pumpAndSettle();
      expect(
        tester.widgetList<ChoiceChip>(find.byType(ChoiceChip)).first.selected,
        isTrue,
      );
      expect(tester.takeException(), isNull);
    });
  }
}
