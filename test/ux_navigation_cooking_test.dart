import 'dart:async';
import 'dart:convert';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/pages/constraints_page.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/pantry/widgets/ingredient_tile.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/pages/recommendations_page.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/services/tutorial_links.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instructions_sheet.dart';
import 'package:cravewise/modules/recommendations/widgets/meal_card.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:cravewise/shared/widgets/index_navigation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

List<Map<String, Object>> catalog74() => List.generate(
  74,
  (i) => {'id': i + 1, 'name': 'ingredient ${i.toString().padLeft(2, '0')}'},
);

Map<String, dynamic> mealResults(int count) => {
  'currency': 'TWD',
  'total_feasible': count,
  'recommendations': List.generate(
    count,
    (i) => <String, dynamic>{
      ...(mockRecommendationResponseJson['recommendations'] as List).first
          as Map,
      'id': i + 1, 'name': 'Meal ${i + 1}',
      // Intentionally different heights exercise measured-index navigation.
      'description': i.isEven
          ? 'Short description.'
          : List.filled(8, 'Longer recipe description.').join(' '),
      'instructions': '  Rinse rice.\n\nSimmer gently; serve.  ',
    },
  ),
};

Future<void> mount(
  WidgetTester tester,
  ProviderContainer container,
  Widget page, {
  double width = 390,
}) async {
  tester.view.physicalSize = Size(width, 844);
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

Future<void> pageJump(WidgetTester tester, int page) async {
  final button = find.byKey(ValueKey('index_page_$page'));
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

void expectPage(WidgetTester tester, int page, int count) {
  final navigation = tester.widget<IndexNavigation>(
    find.byType(IndexNavigation),
  );
  expect(navigation.page, page);
  expect(navigation.pageCount, count);
}

Future<void> closeCookingSheet(WidgetTester tester) async {
  final close = find.byTooltip('Close cooking instructions');
  final scrollable = find
      .descendant(
        of: find.byType(CookingInstructionsSheet),
        matching: find.byType(Scrollable),
      )
      .first;
  await tester.scrollUntilVisible(
    close.hitTestable(),
    -200,
    scrollable: scrollable,
  );
  await tester.tap(close);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'pagination stays calm, selected and accessible on narrow screens',
    (tester) async {
      final semantics = tester.ensureSemantics();
      var selected = 0;
      for (final width in [320.0, 360.0]) {
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.light,
            home: Scaffold(
              body: Center(
                child: SizedBox(
                  width: width - 36,
                  child: IndexNavigation(
                    page: 3,
                    pageCount: 200,
                    onPageSelected: (page) => selected = page,
                  ),
                ),
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();
        expect(find.textContaining('Page '), findsNothing);
        final current = find.byKey(const ValueKey('index_page_3'));
        expect(tester.getSize(current), const Size(48, 48));
        final halo = tester.widget<AnimatedContainer>(
          find.ancestor(of: current, matching: find.byType(AnimatedContainer)),
        );
        final decoration = halo.decoration as BoxDecoration;
        expect(decoration.color, isNull);
        expect(decoration.gradient, isA<RadialGradient>());
        expect(
          decoration.gradient!.colors.every((color) => color.a <= 0.26),
          isTrue,
        );
        expect(
          tester.getSemantics(current),
          matchesSemantics(
            label: 'Page 3 of 200',
            isButton: true,
            isSelected: true,
            hasSelectedState: true,
            isFocusable: true,
            hasEnabledState: true,
            isEnabled: true,
            hasTapAction: true,
            hasFocusAction: true,
          ),
        );
        await tester.tap(find.byTooltip('Next page'));
        expect(selected, 4);
        await tester.tap(find.byTooltip('Previous page'));
        expect(selected, 2);
        await tester.tap(current);
        expect(selected, 3);
        expect(tester.takeException(), isNull);
      }
      semantics.dispose();
    },
  );

  testWidgets(
    '74 ingredients remain reachable in a lazy list; selection survives',
    (tester) async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((_) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse(catalog74());
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const PantryPage());
      expect(find.byType(IngredientTile).evaluate().length, lessThan(30));
      final all = find.byKey(const ValueKey('pantry_view_all'));
      await tester.ensureVisible(all);
      await tester.tap(all);
      await tester.pumpAndSettle();
      expect(find.text('74 shown · 74 ingredients available'), findsOneWidget);
      expect(find.byType(IndexNavigation), findsNothing);
      final scroll = find.byKey(const ValueKey('pantry_ingredient_list'));
      await tester.ensureVisible(scroll);
      final selected = find.byKey(const ValueKey('ingredient_ingredient 60'));
      await tester.scrollUntilVisible(
        selected,
        250,
        scrollable: find
            .descendant(of: scroll, matching: find.byType(Scrollable))
            .first,
      );
      await tester.tap(selected);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'ingredient 00');
      await tester.pumpAndSettle();
      expect(find.byType(IngredientTile), findsOneWidget);
      expect(container.read(pantryProvider), {'ingredient 60'});
      expect(find.byKey(const ValueKey('chip_ingredient 60')), findsOneWidget);
      expect(calls, 1);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'manual ingredient scrolling and global search preserve selection',
    (tester) async {
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter(
          (_) async => MockHttpClientAdapter.jsonResponse(catalog74()),
        );
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      container.read(pantryProvider.notifier).toggle('ingredient 60');
      await mount(tester, container, const PantryPage());
      final all = find.byKey(const ValueKey('pantry_view_all'));
      await tester.ensureVisible(all);
      await tester.tap(all);
      await tester.pumpAndSettle();
      final scroll = find.byKey(const ValueKey('pantry_ingredient_list'));
      await tester.ensureVisible(scroll);
      await tester.timedDrag(
        scroll,
        const Offset(0, -950),
        const Duration(seconds: 2),
      );
      await tester.pumpAndSettle();
      expect(
        tester.widget<ListView>(scroll).controller!.offset,
        greaterThan(0),
      );
      await tester.enterText(find.byType(TextField), 'ingredient 60');
      await tester.pumpAndSettle();
      expect(find.byType(IndexNavigation), findsNothing);
      expect(find.byType(IngredientTile), findsOneWidget);
      expect(tester.widget<ListView>(scroll).controller!.offset, 0);
      expect(container.read(pantryProvider), {'ingredient 60'});
      await tester.enterText(find.byType(TextField), 'no matching ingredient');
      await tester.pumpAndSettle();
      expect(find.textContaining('No ingredients match'), findsOneWidget);
      expect(find.textContaining('Page '), findsNothing);
      await tester.enterText(find.byType(TextField), 'ingredient 60');
      await tester.pumpAndSettle();
      expect(find.byType(IndexNavigation), findsNothing);
      expect(find.byType(IngredientTile), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'numbered recipe pages retain expanded details and reset scroll',
    (tester) async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((_) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse(mealResults(21));
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const RecommendationsPage());
      expect(find.byType(IndexNavigation), findsOneWidget);
      expect(find.text('Previous recipes'), findsNothing);
      expect(find.text('Next recipes'), findsNothing);
      final card = find.byKey(const ValueKey(1));
      final details = find.descendant(
        of: card,
        matching: find.text('Uses 2 from your pantry'),
      );
      await tester.ensureVisible(details);
      await tester.tap(details);
      await tester.pumpAndSettle();
      final scroll = find.byKey(const ValueKey('meal_scroll'));
      final controller = tester.widget<ListView>(scroll).controller!;
      await tester.ensureVisible(find.byKey(const ValueKey('index_page_5')));
      await tester.tap(find.byKey(const ValueKey('index_page_5')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey(21)), findsOneWidget);
      expect(find.byType(MealCard).evaluate().length, lessThanOrEqualTo(5));
      expect(controller.offset, 0);
      await tester.ensureVisible(find.byKey(const ValueKey('index_page_1')));
      await tester.tap(find.byKey(const ValueKey('index_page_1')));
      await tester.pumpAndSettle();
      expect(
        find.descendant(
          of: card,
          matching: find.text('Hide pantry ingredients'),
        ),
        findsOneWidget,
      );
      expect(calls, 1);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'changed constraints stay stale until refresh returns to the first recipe page',
    (tester) async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter(
          (_) async => MockHttpClientAdapter.jsonResponse(
            mealResults(++calls == 1 ? 30 : 6),
          ),
        );
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const RecommendationsPage(), width: 320);
      final scroll = find.byKey(const ValueKey('meal_scroll'));
      var controller = tester.widget<ListView>(scroll).controller!;
      controller.jumpTo(controller.position.maxScrollExtent);
      await tester.pumpAndSettle();
      container.read(constraintsProvider.notifier).setBudget(1000);
      await tester.pumpAndSettle();
      expect(container.read(recommendationsProvider).isStale, isTrue);
      expect(controller.offset, greaterThan(0));
      expect(calls, 1);
      await tester.ensureVisible(find.text('Update now'));
      await tester.tap(find.text('Update now'));
      await tester.pumpAndSettle();
      controller = tester.widget<ListView>(scroll).controller!;
      expect(controller.offset, 0);
      expect(calls, 2);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'budget zero and 1000 are selectable and 1000 is sent to backend',
    (tester) async {
      Map? body;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          body = options.data is String
              ? jsonDecode(options.data)
              : options.data as Map;
          return MockHttpClientAdapter.jsonResponse(mealResults(1));
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const ConstraintsPage(), width: 320);
      final slider = tester.widget<Slider>(find.byType(Slider));
      expect(slider.max, 1000);
      expect(slider.divisions, 100);
      await tester.ensureVisible(find.text('NT\$0'));
      await tester.tap(find.text('NT\$0'));
      await tester.pumpAndSettle();
      expect(container.read(constraintsProvider).budget, 0);
      final preset = find.widgetWithText(ChoiceChip, 'NT\$1000');
      await tester.ensureVisible(preset);
      await tester.tap(preset);
      await tester.pumpAndSettle();
      expect(container.read(constraintsProvider).budget, 1000);
      final request = container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations();
      await tester.pumpAndSettle();
      await request;
      expect(body!['budget'], 1000);
      expect(body!['limit'], 100);
      container.read(constraintsProvider.notifier).setBudget(1200);
      expect(container.read(constraintsProvider).budget, 1000);
      expect(tester.takeException(), isNull);
    },
  );

  test('instructions map verbatim and missing instructions remain honest', () {
    final json = (mealResults(1)['recommendations'] as List).first;
    expect(
      MealRecommendation.fromJson(json).instructions,
      '  Rinse rice.\n\nSimmer gently; serve.  ',
    );
    expect(MealRecommendation.fromJson({'id': 1}).instructions, isEmpty);
  });

  test(
    'YouTube search encodes the full recipe name, spaces and special characters',
    () {
      final uri = youtubeSearchUri('Rice egg congee');
      expect(
        uri.toString(),
        'https://www.youtube.com/results?search_query=Rice+egg+congee+recipe+tutorial',
      );
      expect(
        youtubeSearchUri('Rice & egg / 豆腐').queryParameters['search_query'],
        'Rice & egg / 豆腐 recipe tutorial',
      );
    },
  );

  for (final outcome in ['success', 'false', 'exception']) {
    testWidgets(
      'instructions open and close; YouTube launcher $outcome is handled',
      (tester) async {
        Uri? launched;
        final container = ProviderContainer(
          overrides: [
            tutorialLauncherProvider.overrideWithValue((uri) async {
              launched = uri;
              if (outcome == 'exception') throw StateError('No handler');
              return outcome == 'success';
            }),
          ],
        );
        addTearDown(container.dispose);
        final meal = MealRecommendation.fromJson(
          (mealResults(1)['recommendations'] as List).first,
        );
        await mount(
          tester,
          container,
          Scaffold(
            body: SingleChildScrollView(child: MealCard(meal: meal, number: 1)),
          ),
        );
        expect(launched, isNull);
        final action = find.text('Cooking Instructions');
        await tester.ensureVisible(action);
        await tester.tap(action);
        await tester.pumpAndSettle();
        expect(find.byType(CookingInstructionsSheet), findsOneWidget);
        expect(find.text('Rinse rice.'), findsOneWidget);
        expect(find.text('Simmer gently; serve.'), findsOneWidget);
        expect(
          find.text('35 min · 2 servings · NT\$1.44 estimated additional'),
          findsOneWidget,
        );
        expect(find.text('From your pantry'), findsOneWidget);
        expect(find.text('To pick up'), findsOneWidget);
        expect(launched, isNull); // Opening instructions never loads a video.
        final youtube = find.text('Search tutorials on YouTube');
        await tester.ensureVisible(youtube);
        await tester.tap(youtube);
        await tester.pumpAndSettle();
        expect(launched, youtubeSearchUri(meal.name));
        expect(
          find.text('Could not open YouTube. Please try again.'),
          outcome == 'success' ? findsNothing : findsOneWidget,
        );
        await closeCookingSheet(tester);
        expect(find.byType(CookingInstructionsSheet), findsNothing);
        expect(tester.takeException(), isNull);
      },
    );
  }

  testWidgets(
    'closing instructions while launcher is pending is lifecycle safe',
    (tester) async {
      final pending = Completer<bool>();
      final container = ProviderContainer(
        overrides: [
          tutorialLauncherProvider.overrideWithValue((_) => pending.future),
        ],
      );
      addTearDown(container.dispose);
      final meal = MealRecommendation.fromJson(
        (mealResults(1)['recommendations'] as List).first,
      );
      await mount(
        tester,
        container,
        Scaffold(body: MealCard(meal: meal, number: 1)),
      );
      await tester.tap(find.text('Cooking Instructions'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Search tutorials on YouTube'));
      await tester.tap(find.text('Search tutorials on YouTube'));
      await tester.pumpAndSettle();
      expect(find.text('Opening YouTube…'), findsOneWidget);
      await closeCookingSheet(tester);
      pending.complete(false);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    },
  );
}
