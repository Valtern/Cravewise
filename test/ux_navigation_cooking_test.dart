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

  testWidgets('74 ingredients remain continuous; jumps and selection survive', (
    tester,
  ) async {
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
    expect(find.byType(IngredientTile), findsNWidgets(74));
    expectPage(tester, 1, 5);
    final scroll = find.byKey(const ValueKey('indexed_scroll'));
    expect(
      tester.getSize(scroll).height,
      lessThanOrEqualTo(
        tester.getSize(find.byType(IngredientTile).first).height * 15 + 15,
      ),
    );
    await pageJump(tester, 2);
    expectPage(tester, 2, 5);
    expect(
      tester
          .getTopLeft(find.byKey(const ValueKey('ingredient_ingredient 15')))
          .dy,
      closeTo(tester.getTopLeft(scroll).dy, 2),
    );
    await pageJump(tester, 5);
    expectPage(tester, 5, 5);
    final selected = find.byKey(const ValueKey('ingredient_ingredient 60'));
    expect(
      tester.getTopLeft(selected).dy,
      closeTo(tester.getTopLeft(scroll).dy, 2),
    );
    await tester.ensureVisible(selected);
    await tester.tap(selected);
    await tester.pumpAndSettle();
    await pageJump(tester, 1);
    expect(container.read(pantryProvider), {'ingredient 60'});
    expect(find.byKey(const ValueKey('chip_ingredient 60')), findsOneWidget);
    expect(calls, 1);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'manual ingredient scrolling updates page; search resets and keeps selection',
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
      final scroll = find.byKey(const ValueKey('indexed_scroll'));
      await tester.ensureVisible(scroll);
      await tester.timedDrag(
        scroll,
        const Offset(0, -950),
        const Duration(seconds: 2),
      );
      await tester.pumpAndSettle();
      expectPage(tester, 2, 5);
      await tester.enterText(find.byType(TextField), 'ingredient 6');
      await tester.pumpAndSettle();
      expectPage(tester, 1, 1);
      expect(find.byType(IngredientTile), findsNWidgets(10));
      expect(
        tester.widget<SingleChildScrollView>(scroll).controller!.offset,
        0,
      );
      expect(container.read(pantryProvider), {'ingredient 60'});
      await tester.enterText(find.byType(TextField), 'no matching ingredient');
      await tester.pumpAndSettle();
      expect(find.textContaining('No ingredients match'), findsOneWidget);
      expect(find.textContaining('Page '), findsNothing);
      await tester.enterText(find.byType(TextField), 'ingredient 60');
      await tester.pumpAndSettle();
      expectPage(tester, 1, 1);
      expect(find.byType(IngredientTile), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'meals jump by five using actual variable heights without API calls',
    (tester) async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          calls++;
          final body = options.data is String
              ? jsonDecode(options.data)
              : options.data;
          expect(body['limit'], 100);
          return MockHttpClientAdapter.jsonResponse(mealResults(21));
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const RecommendationsPage());
      expect(find.byType(MealCard).evaluate().length, lessThan(10));
      expectPage(tester, 1, 5);
      final scroll = find.byKey(const ValueKey('indexed_scroll'));
      final controller = tester.widget<CustomScrollView>(scroll).controller!;
      controller.jumpTo(100);
      await tester.pumpAndSettle();
      await pageJump(tester, 1);
      expect(controller.offset, 0);
      await pageJump(tester, 2);
      expectPage(tester, 2, 5);
      expect(
        tester.getTopLeft(find.byKey(const ValueKey(6))).dy,
        closeTo(tester.getTopLeft(scroll).dy, 2),
      );
      // Expand a card; jumping must account for its changed layout height.
      final details = find.descendant(
        of: find.byKey(const ValueKey(6)),
        matching: find.text('Uses 2 from your pantry'),
      );
      await tester.ensureVisible(details);
      await tester.tap(details);
      await tester.pumpAndSettle();
      await pageJump(tester, 3);
      expect(
        tester.getTopLeft(find.byKey(const ValueKey(11))).dy,
        closeTo(tester.getTopLeft(scroll).dy, 2),
      );
      await pageJump(tester, 5);
      expectPage(tester, 5, 5);
      expect(
        tester.getTopLeft(find.byKey(const ValueKey(21))).dy,
        closeTo(tester.getTopLeft(scroll).dy, 2),
      );
      await tester.ensureVisible(scroll);
      await tester.timedDrag(
        scroll,
        const Offset(0, 700),
        const Duration(seconds: 2),
      );
      await tester.pumpAndSettle();
      expectPage(tester, 4, 5);
      await pageJump(tester, 3);
      await pageJump(tester, 2);
      expect(
        find.descendant(
          of: find.byKey(const ValueKey(6)),
          matching: find.text('Hide pantry ingredients'),
        ),
        findsOneWidget,
      );
      expect(calls, 1);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'new response resets meal pagination and changed budget remains stale',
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
      await mount(tester, container, const RecommendationsPage());
      await pageJump(tester, 6);
      expectPage(tester, 6, 6);
      container.read(constraintsProvider.notifier).setBudget(1000);
      await tester.pumpAndSettle();
      expect(container.read(recommendationsProvider).isStale, isTrue);
      expectPage(tester, 6, 6);
      expect(calls, 1);
      await tester.ensureVisible(find.text('Update now'));
      await tester.tap(find.text('Update now'));
      await tester.pumpAndSettle();
      expectPage(tester, 1, 2);
      expect(
        tester
            .widget<CustomScrollView>(
              find.byKey(const ValueKey('indexed_scroll')),
            )
            .controller!
            .offset,
        0,
      );
      expect(calls, 2);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('100 results have compact controls without overflow at 320px', (
    tester,
  ) async {
    final dio = Dio()
      // Large mock JSON otherwise invokes a real decoding isolate, outside
      // the widget test's deterministic clock.
      ..transformer = SyncTransformer()
      ..httpClientAdapter = MockHttpClientAdapter(
        (_) async => MockHttpClientAdapter.jsonResponse(mealResults(100)),
      );
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    await mount(tester, container, const RecommendationsPage(), width: 320);
    expectPage(tester, 1, 20);
    expect(find.byKey(const ValueKey('index_page_20')), findsOneWidget);
    expect(find.byKey(const ValueKey('index_page_12')), findsNothing);
    await pageJump(tester, 20);
    expectPage(tester, 20, 20);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    '1000 returned meals mount only nearby cards, including remote shortcuts',
    (tester) async {
      final dio = Dio()
        ..transformer = SyncTransformer()
        ..httpClientAdapter = MockHttpClientAdapter(
          (_) async => MockHttpClientAdapter.jsonResponse(mealResults(1000)),
        );
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await mount(tester, container, const RecommendationsPage());
      expectPage(tester, 1, 200);
      expect(find.byType(MealCard).evaluate().length, lessThan(10));
      expect(find.byKey(const ValueKey(996)), findsNothing);
      await pageJump(tester, 200);
      expectPage(tester, 200, 200);
      expect(find.byType(MealCard).evaluate().length, lessThan(10));
      final scroll = find.byKey(const ValueKey('indexed_scroll'));
      expect(
        tester.getTopLeft(find.byKey(const ValueKey(996))).dy,
        closeTo(tester.getTopLeft(scroll).dy, 2),
      );
      await tester.ensureVisible(scroll);
      await tester.timedDrag(
        scroll,
        const Offset(0, 700),
        const Duration(seconds: 2),
      );
      await tester.pumpAndSettle();
      expectPage(tester, 199, 200);
      expect(find.byType(MealCard).evaluate().length, lessThan(10));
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
        expect(find.text(meal.instructions), findsOneWidget);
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
        await tester.ensureVisible(
          find.byTooltip('Close cooking instructions'),
        );
        await tester.tap(find.byTooltip('Close cooking instructions'));
        await tester.pumpAndSettle();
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
      await tester.ensureVisible(find.byTooltip('Close cooking instructions'));
      await tester.tap(find.byTooltip('Close cooking instructions'));
      await tester.pumpAndSettle();
      pending.complete(false);
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    },
  );
}
