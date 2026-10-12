import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/widgets/recipe_discovery_summary.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('catalog, category and exclusion evidence fits a narrow screen', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final response = RecommendationResponse.fromJson({
      'currency': 'TWD',
      'total_feasible': 52,
      'recommendations': [],
      'discovery': {
        'catalog_total': 700,
        'category_total': 310,
        'categories': {
          'main': 280,
          'breakfast': 30,
          'side': 200,
          'dessert': 190,
        },
        'excluded': {
          'unknown_quantity': 100,
          'unpriced': 80,
          'over_budget': 78,
        },
      },
    });
    await tester.pumpWidget(
      MaterialApp(
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(
            context,
          ).copyWith(textScaler: TextScaler.linear(1.8)),
          child: child!,
        ),
        home: Scaffold(
          body: SingleChildScrollView(
            child: RecipeDiscoverySummary(
              discovery: response.discovery!,
              matches: response.totalFeasible,
              unlimited: false,
            ),
          ),
        ),
      ),
    );
    expect(find.textContaining('700 in the catalog'), findsOneWidget);
    expect(find.textContaining('310 in this category'), findsOneWidget);
    await tester.tap(find.text('About these results'));
    await tester.pumpAndSettle();
    expect(
      find.textContaining('390 recipes are in other categories'),
      findsOneWidget,
    );
    expect(find.textContaining('100 — Missing amounts'), findsOneWidget);
    expect(
      find.textContaining('80 — Missing compatible price'),
      findsOneWidget,
    );
    expect(find.textContaining('78 — Estimated cost exceeds'), findsOneWidget);
    expect(find.text('Main dishes: 280'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test('older cached responses remain readable without discovery fields', () {
    expect(
      RecommendationResponse.fromJson({'recommendations': []}).discovery,
      isNull,
    );
  });
}
