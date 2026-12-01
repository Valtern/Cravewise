import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/auth/models/customer_preferences.dart';
import 'package:cravewise/modules/constraints/models/meal_constraints.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/widgets/craving_input.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  test(
    'cravings are transient, normalized and part of request/cache identity',
    () async {
      final requests = <Map>[];
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          requests.add(Map.of(options.data as Map));
          return MockHttpClientAdapter.jsonResponse({
            ...mockRecommendationResponseJson,
            'craving_status': 'semantic',
          });
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final needs = container.read(constraintsProvider.notifier);
      final results = container.read(recommendationsProvider.notifier);
      await results.fetchRecommendations();
      needs.setCraving('  warm\n creamy  ');
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await results.fetchRecommendations();
      needs.setCraving('warm creamy');
      await results.fetchRecommendations();
      needs.setCraving('');
      await results.fetchRecommendations();
      expect(requests.map((r) => r['craving']), ['', 'warm creamy']);
      expect(
        const MealConstraints(craving: 'warm'),
        isNot(const MealConstraints()),
      );
      final saved = CustomerPreferences(
        pantry: const {},
        constraints: const MealConstraints(craving: 'warm'),
      );
      expect(saved.toJson().containsKey('craving'), isFalse);
    },
  );

  test('older and fallback responses have understandable craving state', () {
    expect(
      RecommendationResponse.fromJson(
        mockRecommendationResponseJson,
      ).cravingMessage,
      isNull,
    );
    for (final status in [
      'vague',
      'restriction_guidance',
      'weak_match',
      'source_title',
      'unavailable',
    ]) {
      final response = RecommendationResponse.fromJson({
        ...mockRecommendationResponseJson,
        'craving_status': status,
      });
      expect(response.cravingMessage, isNotEmpty);
    }
  });

  for (final width in [320.0, 430.0]) {
    testWidgets(
      'bounded craving form submits explicitly and clears at $width',
      (tester) async {
        tester.view.physicalSize = Size(width, 1000);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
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
        await tester.pumpWidget(
          UncontrolledProviderScope(
            container: container,
            child: MaterialApp(
              theme: AppTheme.light,
              home: const Scaffold(
                body: SingleChildScrollView(child: CravingInput()),
              ),
            ),
          ),
        );
        final input = find.byKey(const ValueKey('craving_input'));
        await tester.enterText(input, 'Something crispy with chicken');
        await tester.pump();
        expect(requests, isEmpty);
        await tester.tap(find.text('Find my craving'));
        await tester.pumpAndSettle();
        expect(requests.single['craving'], 'Something crispy with chicken');
        expect(find.text('Food restrictions in Your Needs'), findsOneWidget);
        await tester.tap(find.text('Browse normally'));
        await tester.pumpAndSettle();
        expect(requests.last['craving'], '');
        expect(tester.widget<TextField>(input).controller!.text, '');
        await tester.enterText(input, 'a' * 301);
        expect(tester.widget<TextField>(input).controller!.text.length, 300);
        expect(tester.takeException(), isNull);
      },
    );
  }
}
