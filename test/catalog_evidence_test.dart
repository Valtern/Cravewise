import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/pantry/widgets/ingredient_tile.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/services/tutorial_links.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instructions_sheet.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:cravewise/shared/widgets/index_navigation.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

Map<String, dynamic> reviewedMeal() => {
  'id': 101,
  'name': 'Chocolate Mousse',
  'prep_minutes': 30,
  'servings': 4,
  'description': '30 minutes preparation plus 4–6 hours refrigerated chilling.',
  'instructions': 'Whip the cream. Chill for 4–6 hours before serving.',
  'estimated_additional_cost': '12.00',
  'covered_ingredients': <Map<String, dynamic>>[],
  'missing_ingredients': [
    {
      'name': 'egg',
      'quantity': '3',
      'unit': 'piece',
      'estimated_cost': '12.00',
      'pricing': {
        'evidence_class': 'standard_unit',
        'kind': 'retail',
        'conversion': {
          'grams_per_target_unit': '60',
          'factor_source': 'Taiwan Ministry of Agriculture Food Balance Table',
          'factor_url':
              'https://eng.moa.gov.tw/upload/files/eng_web_structure/2505782/BB_B01_112.pdf',
          'limitations':
              'Actual egg mass varies; this is not a directly observed price per egg.',
        },
      },
    },
  ],
  'attribution': {
    'source': 'wikibooks',
    'page_title': 'Cookbook:Chocolate Mousse',
    'source_url': 'https://en.wikibooks.org/wiki/Cookbook:Chocolate_Mousse',
    'revision_url': 'https://en.wikibooks.org/w/index.php?oldid=4587252',
    'revision_id': '4587252',
    'history_url':
        'https://en.wikibooks.org/wiki/Cookbook:Chocolate_Mousse?action=history',
    'license_name': 'Creative Commons Attribution-ShareAlike 4.0',
    'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
    'credit': 'Wikibooks contributors',
    'additional_credit': 'Translated from German Wikibooks contributors.',
    'additional_source_url':
        'https://de.wikibooks.org/wiki/Kochbuch/_Mousse_au_chocolat',
    'changes': 'Ingredient quantities normalized; source chilling retained.',
  },
};

Future<void> mountEvidence(
  WidgetTester tester,
  ProviderContainer container,
  Widget page,
) async {
  tester.view.physicalSize = const Size(320, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(theme: AppTheme.light, home: page),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  test(
    'modeled references are clearly separated from official observations',
    () {
      expect(
        PricingProvenance.fromJson({
          'evidence_class': 'modeled',
          'kind': 'retail',
        }).label,
        'Modeled Taiwan price estimate',
      );
      expect(
        PricingProvenance.fromJson({
          'evidence_class': 'category_estimate',
        }).label,
        'Category price estimate',
      );
    },
  );
  test('unknown source metadata and pantry measures stay honest', () {
    final meal = MealRecommendation.fromJson(
      reviewedMeal()..addAll({
        'prep_minutes': null,
        'servings': null,
        'covered_ingredients': [
          {
            'name': 'sugar',
            'quantity': null,
            'unit': 'g',
            'source_measure': '1–2 cups sugar, to taste',
          },
        ],
      }),
    );
    expect(meal.prepMinutes, isNull);
    expect(meal.servings, isNull);
    expect(meal.timingLabel, 'Time unspecified');
    expect(meal.servingsLabel, 'Yield unspecified');
    expect(
      meal.coveredIngredients.single.amountLabel,
      '1–2 cups sugar, to taste',
    );
  });

  testWidgets('cooking view renders unknown source values at phone width', (
    tester,
  ) async {
    final container = ProviderContainer();
    addTearDown(container.dispose);
    final meal = MealRecommendation.fromJson(
      reviewedMeal()..addAll({
        'prep_minutes': null,
        'servings': null,
        'covered_ingredients': [
          {
            'name': 'sugar',
            'quantity': null,
            'unit': 'g',
            'source_measure': '1–2 cups sugar, to taste',
          },
        ],
      }),
    );
    await mountEvidence(
      tester,
      container,
      Scaffold(body: CookingInstructionsSheet(meal: meal)),
    );
    expect(find.textContaining('Time unspecified'), findsOneWidget);
    expect(find.textContaining('Yield unspecified'), findsOneWidget);
    expect(find.textContaining('1–2 cups sugar, to taste'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  test('optional evidence preserves older recommendation payloads', () {
    final legacy = MealRecommendation.fromJson(
      (mockRecommendationResponseJson['recommendations'] as List).first,
    );
    expect(legacy.attribution, isNull);
    expect(legacy.missingIngredients.first.pricing, isNull);
    expect(legacy.estimatedAdditionalCost, '1.44');
    final reviewed = MealRecommendation.fromJson(reviewedMeal());
    expect(reviewed.attribution!.revisionId, '4587252');
    expect(
      reviewed.attribution!.additionalCredit,
      'Translated from German Wikibooks contributors.',
    );
    expect(
      reviewed.missingIngredients.first.pricing!.label,
      'Standard unit estimate',
    );
    expect(
      reviewed
          .missingIngredients
          .first
          .pricing!
          .conversion!['grams_per_target_unit'],
      '60',
    );
    expect(
      MealRecommendation.fromJson({'attribution': null}).attribution,
      isNull,
    );
  });

  test('evidence links accept only HTTPS reviewed hosts without credentials', () {
    expect(
      catalogEvidenceUri('https://en.wikibooks.org/w/index.php?oldid=4587252'),
      isNotNull,
    );
    expect(
      catalogEvidenceUri('https://creativecommons.org/licenses/by-sa/4.0/'),
      isNotNull,
    );
    expect(
      catalogEvidenceUri(
        'https://fns-prod.azureedge.us/sites/default/files/resource-files/HarvestofRecipes.pdf#page=71',
      ),
      isNotNull,
    );
    for (final url in [
      'javascript:alert(1)',
      'http://en.wikibooks.org/wiki/Cookbook:Chocolate_Mousse',
      'https://en.wikibooks.org.evil.example/recipe',
      'https://fns-prod.azureedge.us.evil.example/recipe',
      'https://user@en.wikibooks.org/recipe',
      'https://en.wikibooks.org:8443/recipe',
      'https://example.com/evidence',
    ]) {
      expect(catalogEvidenceUri(url), isNull, reason: url);
    }
  });

  testWidgets(
    'reviewed recipe credit, license, timing and estimate are visible',
    (tester) async {
      final launched = <Uri>[];
      final container = ProviderContainer(
        overrides: [
          tutorialLauncherProvider.overrideWithValue((uri) async {
            launched.add(uri);
            return true;
          }),
        ],
      );
      addTearDown(container.dispose);
      await mountEvidence(
        tester,
        container,
        Scaffold(
          body: CookingInstructionsSheet(
            meal: MealRecommendation.fromJson(reviewedMeal()),
          ),
        ),
      );
      expect(
        find.textContaining('4–6 hours refrigerated chilling'),
        findsOneWidget,
      );
      expect(find.text('Standard unit estimate'), findsOneWidget);
      expect(find.text('Uses a 60 g whole egg standard.'), findsOneWidget);
      expect(
        find.textContaining('not a directly observed price per egg'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.text('Source and credits'),
        180,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('Credit: Wikibooks contributors'), findsNothing);
      await tester.tap(find.text('Source and credits'));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.text('Credit: Wikibooks contributors'),
        100,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('Credit: Wikibooks contributors'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('Translated from German Wikibooks contributors.'),
        100,
        scrollable: find.byType(Scrollable).first,
      );
      expect(
        find.text('Translated from German Wikibooks contributors.'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.text('License: Creative Commons Attribution-ShareAlike 4.0'),
        100,
        scrollable: find.byType(Scrollable).first,
      );
      expect(
        find.text('License: Creative Commons Attribution-ShareAlike 4.0'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.text('Reviewed revision: 4587252'),
        100,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('Reviewed revision: 4587252'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.textContaining('Adapted for CraveWise:'),
        100,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.textContaining('Adapted for CraveWise:'), findsOneWidget);
      expect(launched, isEmpty);

      for (final label in [
        'Conversion evidence',
        'Original recipe source',
        'Reviewed revision',
        'Contributor history',
        'CC BY-SA license',
      ]) {
        final link = find.widgetWithText(TextButton, label);
        final scroll = tester.state<ScrollableState>(
          find.byType(Scrollable).first,
        );
        scroll.position.jumpTo(0);
        await tester.pumpAndSettle();
        await tester.scrollUntilVisible(
          link,
          100,
          scrollable: find.byType(Scrollable).first,
        );
        await tester.ensureVisible(link);
        await tester.pumpAndSettle();
        await tester.tap(link);
        await tester.pumpAndSettle();
      }
      expect(launched.map((uri) => uri.host), [
        'eng.moa.gov.tw',
        'de.wikibooks.org',
        'en.wikibooks.org',
        'en.wikibooks.org',
        'creativecommons.org',
      ]);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('untrusted attribution links never reach the launcher', (
    tester,
  ) async {
    var launches = 0;
    final json = reviewedMeal();
    json['missing_ingredients'] = <Map<String, dynamic>>[];
    json['attribution'] = {
      ...(json['attribution'] as Map<String, dynamic>),
      'source_url': 'https://example.com/recipe',
      'revision_url': 'javascript:alert(1)',
      'history_url': 'http://en.wikibooks.org/history',
      'license_url': 'https://creativecommons.org.evil.example/license',
      'additional_source_url': 'https://example.com/original',
    };
    final container = ProviderContainer(
      overrides: [
        tutorialLauncherProvider.overrideWithValue((uri) async {
          launches++;
          return true;
        }),
      ],
    );
    addTearDown(container.dispose);
    await mountEvidence(
      tester,
      container,
      Scaffold(
        body: CookingInstructionsSheet(meal: MealRecommendation.fromJson(json)),
      ),
    );
    expect(find.widgetWithText(TextButton, 'Source recipe'), findsNothing);
    expect(
      find.widgetWithText(TextButton, 'Original recipe source'),
      findsNothing,
    );
    expect(find.widgetWithText(TextButton, 'Reviewed revision'), findsNothing);
    expect(
      find.widgetWithText(TextButton, 'Contributor history'),
      findsNothing,
    );
    expect(find.widgetWithText(TextButton, 'CC BY-SA license'), findsNothing);
    expect(launches, 0);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    '93 API pantry choices remain reachable, searchable and selected',
    (tester) async {
      final catalog = [
        ...List.generate(
          91,
          (index) => {
            'id': index + 1,
            'name': 'ingredient ${index.toString().padLeft(2, '0')}',
          },
        ),
        {'id': 92, 'name': 'dark chocolate'},
        {'id': 93, 'name': 'silken tofu'},
      ];
      var catalogRequests = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          expect(options.path, '/api/v1/ingredients');
          catalogRequests++;
          return MockHttpClientAdapter.jsonResponse(catalog);
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mountEvidence(tester, container, const PantryPage());
      expect(find.byType(IngredientTile).evaluate().length, lessThan(30));
      final all = find.byKey(const ValueKey('pantry_view_all'));
      await tester.ensureVisible(all);
      await tester.tap(all);
      await tester.pumpAndSettle();
      expect(find.text('93 shown · 93 ingredients available'), findsOneWidget);
      expect(find.byType(IndexNavigation), findsNothing);
      final silken = find.byKey(const ValueKey('ingredient_silken tofu'));
      final list = find.byKey(const ValueKey('pantry_ingredient_list'));
      await tester.ensureVisible(list);
      await tester.scrollUntilVisible(
        silken,
        250,
        scrollable: find
            .descendant(of: list, matching: find.byType(Scrollable))
            .first,
      );
      await tester.tap(silken);
      await tester.pumpAndSettle();
      expect(container.read(pantryProvider), {'silken tofu'});
      await tester.enterText(find.byType(TextField), 'dark chocolate');
      await tester.pumpAndSettle();
      expect(find.byType(IngredientTile), findsOneWidget);
      expect(find.text('Dark chocolate'), findsOneWidget);
      expect(find.byKey(const ValueKey('chip_silken tofu')), findsOneWidget);
      expect(find.byType(IndexNavigation), findsNothing);
      await tester.enterText(find.byType(TextField), '');
      await tester.pumpAndSettle();
      expect(find.byType(IngredientTile).evaluate().length, lessThan(30));
      expect(find.text('93 shown · 93 ingredients available'), findsOneWidget);
      expect(container.read(pantryProvider), {'silken tofu'});
      expect(catalogRequests, 1);
      expect(tester.takeException(), isNull);
    },
  );
}
