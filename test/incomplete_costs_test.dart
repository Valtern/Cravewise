import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/pages/recommendations_page.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

const _strict = '/api/v1/recommendations';
const _browse = '$_strict/incomplete-costs';
const _open = 'Browse recipes with incomplete prices';
const _heading = 'Recipes with incomplete prices';
const _revisionA =
    'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa';
const _revisionB =
    'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb';

Map<String, dynamic> _page({
  required int offset,
  int total = 26,
  String? confirmedPriceRevision = _revisionA,
}) => {
  'currency': 'TWD',
  'total_unresolved': total,
  'catalog_revision': 'browse-demo',
  if (confirmedPriceRevision != null)
    'confirmed_price_revision': confirmedPriceRevision,
  'recipes': [
    for (var i = offset; i < total && i < offset + 25; i++)
      {
        'id': i + 200,
        'name': 'Unresolved recipe ${i + 1}',
        'estimated_additional_cost': null,
        'known_subtotal': i == 0 ? '24.00' : null,
      },
  ],
};

Map<String, dynamic> _confirmedWithPromotedRecipe(String revision) => {
  'currency': 'TWD',
  'total_feasible': 1,
  'confirmed_price_revision': revision,
  'recommendations': [
    {
      'id': 200,
      'name': 'Unresolved recipe 1',
      'estimated_additional_cost': '30',
    },
  ],
};

Future<ProviderContainer> _pumpPage(
  WidgetTester tester,
  Future<ResponseBody> Function(RequestOptions) handler, {
  bool largeText = false,
  bool strictEmpty = false,
  String cravingStatus = 'empty',
  Future<ResponseBody> Function(RequestOptions)? strictHandler,
}) async {
  if (largeText) {
    tester.view.physicalSize = const Size(320, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
  }
  final dio = Dio()
    ..httpClientAdapter = MockHttpClientAdapter((options) async {
      if (options.path == _strict) {
        if (strictHandler != null) return strictHandler(options);
        return MockHttpClientAdapter.jsonResponse({
          ...mockRecommendationResponseJson,
          'craving_status': cravingStatus,
          'confirmed_price_revision': _revisionA,
          if (strictEmpty) ...{'total_feasible': 0, 'recommendations': []},
        });
      }
      expect(options.path, _browse);
      return handler(options);
    });
  final container = ProviderContainer(
    overrides: [dioProvider.overrideWithValue(dio)],
  );
  addTearDown(container.dispose);
  addTearDown(() => dio.close(force: true));
  container.read(constraintsProvider.notifier).setBudget(300);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(
        theme: AppTheme.light,
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(
            textScaler: TextScaler.linear(largeText ? 2 : 1),
            disableAnimations: true,
          ),
          child: child!,
        ),
        home: const RecommendationsPage(),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return container;
}

Future<void> _tap(WidgetTester tester, Finder finder) async {
  await tester.ensureVisible(finder);
  await tester.tap(finder);
  await tester.pump();
}

void main() {
  testWidgets('explicit opt-in, retry and empty state fit large text', (
    tester,
  ) async {
    var calls = 0;
    final pending = Completer<ResponseBody>();
    final container = await _pumpPage(tester, (options) async {
      calls++;
      if (calls == 1) return pending.future;
      return MockHttpClientAdapter.jsonResponse(_page(offset: 0, total: 0));
    }, largeText: true);
    expect(find.text('Rice egg congee'), findsOneWidget);
    expect(find.text(_heading), findsOneWidget);
    expect(calls, 0);
    await _tap(tester, find.text(_open));
    expect(
      find.text('Loading recipes with incomplete prices…'),
      findsOneWidget,
    );
    pending.complete(MockHttpClientAdapter.jsonResponse({}, statusCode: 503));
    await tester.pumpAndSettle();
    expect(
      find.text('Could not load recipes with incomplete prices.'),
      findsOneWidget,
    );
    await _tap(tester, find.text('Retry browsing'));
    await tester.pumpAndSettle();
    expect(
      find.text('No recipes with incomplete prices for these needs.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);

    container.read(constraintsProvider.notifier).setNoLimit();
    await tester.pumpAndSettle();
    expect(find.text(_heading), findsNothing);
    expect(tester.takeException(), isNull);
    container.read(constraintsProvider.notifier).setBudget(300);
    await tester.pumpAndSettle();
    expect(find.text(_open), findsOneWidget);
    expect(calls, 2);
  });

  testWidgets('forwards needs, shows only subtotals, and pages in batches', (
    tester,
  ) async {
    final offsets = <int>[];
    final container = await _pumpPage(tester, (options) async {
      final payload = Map<String, dynamic>.from(options.data as Map);
      offsets.add(payload['offset'] as int);
      expect(payload['budget'], 300);
      expect(payload['available_ingredients'], ['rice']);
      expect(payload['restrictions'], ['egg']);
      expect(payload['recipe_scope'], 'main');
      expect(payload['craving'], 'fried noodles');
      return MockHttpClientAdapter.jsonResponse(
        _page(offset: payload['offset'] as int),
      );
    });
    container.read(pantryProvider.notifier).restore({'rice'});
    final constraints = container.read(constraintsProvider.notifier);
    constraints.toggleRestriction('egg');
    constraints.setRecipeScope('main');
    constraints.setCraving('fried noodles');
    final strict = container.read(recommendationsProvider.notifier);
    unawaited(strict.fetchRecommendations());
    await tester.pumpAndSettle();
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(find.text(r'NT$24 known subtotal'), findsOneWidget);
    expect(find.text('Price unavailable'), findsWidgets);
    expect(
      find.text('Sorted by pantry overlap, independently of your craving.'),
      findsOneWidget,
    );
    expect(offsets, [0]);
    await _tap(tester, find.bySemanticsLabel('Page 2 of 6'));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 6'), findsOneWidget);
    expect(offsets, [0]);
    await _tap(tester, find.bySemanticsLabel('Page 6 of 6'));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 26'), findsOneWidget);
    expect(offsets, [0, 25]);
    expect(container.read(recommendationsProvider).response!.totalFeasible, 1);
  });

  testWidgets('dietary guidance holds browsing regardless of eligibility', (
    tester,
  ) async {
    await _pumpPage(
      tester,
      (_) => throw StateError('Browse must stay off for dietary guidance'),
      cravingStatus: 'restriction_guidance',
    );
    expect(find.text(_open), findsNothing);
    expect(
      find.textContaining('Set food restrictions in Your Needs'),
      findsOneWidget,
    );
  });

  testWidgets('zero confirmed meals still allow independent browsing', (
    tester,
  ) async {
    await _pumpPage(
      tester,
      (_) async {
        return MockHttpClientAdapter.jsonResponse(_page(offset: 0, total: 1));
      },
      strictEmpty: true,
      largeText: true,
    );
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 1'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsOneWidget);
    await _tap(tester, find.byTooltip('Open Unresolved recipe 1'));
    await tester.pumpAndSettle();
    expect(find.textContaining(r'NT$24 known subtotal'), findsWidgets);
    expect(
      find.text('Check the full ingredient cost before shopping.'),
      findsOneWidget,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('budget and cook-now changes discard a pending browse response', (
    tester,
  ) async {
    var requests = 0;
    final pending = Completer<ResponseBody>();
    final container = await _pumpPage(tester, (_) {
      requests++;
      return pending.future;
    });
    await _tap(tester, find.text(_open));
    final constraints = container.read(constraintsProvider.notifier);
    constraints.setBudget(0);
    await tester.pumpAndSettle();
    expect(find.text(_heading), findsNothing);
    pending.complete(MockHttpClientAdapter.jsonResponse(_page(offset: 0)));
    await tester.pumpAndSettle();
    constraints.setBudget(300);
    await tester.pumpAndSettle();
    expect(find.text(_open), findsOneWidget);
    expect(find.text('Unresolved recipe 1'), findsNothing);
    constraints.setCookNow(true);
    await tester.pumpAndSettle();
    expect(find.text(_heading), findsNothing);
    expect(requests, 1);
  });

  testWidgets('an older API leaves the confirmed recipes usable', (
    tester,
  ) async {
    await _pumpPage(
      tester,
      (_) async => MockHttpClientAdapter.jsonResponse({}, statusCode: 404),
    );
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(
      find.text('This server version has yet to add price browsing.'),
      findsOneWidget,
    );
    expect(find.text('Retry browsing'), findsNothing);
    expect(find.text('Rice egg congee'), findsOneWidget);
    await _tap(tester, find.text('Hide these recipes'));
    expect(find.text(_open), findsOneWidget);
  });

  testWidgets('confirmed refresh removes an open subtotal before promotion', (
    tester,
  ) async {
    var confirmedCalls = 0;
    final refresh = Completer<ResponseBody>();
    await _pumpPage(
      tester,
      (_) async =>
          MockHttpClientAdapter.jsonResponse(_page(offset: 0, total: 1)),
      strictHandler: (_) async {
        if (++confirmedCalls == 2) return refresh.future;
        return MockHttpClientAdapter.jsonResponse({
          ...mockRecommendationResponseJson,
          'confirmed_price_revision': _revisionA,
        });
      },
    );
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 1'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsOneWidget);

    await _tap(tester, find.byTooltip('Refresh recommendations'));
    expect(find.text('Refreshing meals...'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsNothing);
    refresh.complete(
      MockHttpClientAdapter.jsonResponse(
        _confirmedWithPromotedRecipe(_revisionB),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 1'), findsOneWidget);
    expect(find.text(r'NT$30 estimated additional'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsNothing);
    expect(find.text(_open), findsOneWidget);
    expect(confirmedCalls, 2);
  });

  testWidgets('opening browse rejects newer prices until confirmed refresh', (
    tester,
  ) async {
    var confirmedCalls = 0;
    var browseCalls = 0;
    await _pumpPage(
      tester,
      (_) async {
        browseCalls++;
        return MockHttpClientAdapter.jsonResponse(
          _page(offset: 0, total: 1, confirmedPriceRevision: _revisionB),
        );
      },
      strictHandler: (_) async => MockHttpClientAdapter.jsonResponse(
        ++confirmedCalls == 1
            ? _confirmedWithPromotedRecipe(_revisionA)
            : {
                ...mockRecommendationResponseJson,
                'confirmed_price_revision': _revisionB,
              },
      ),
    );
    expect(find.text(r'NT$30 estimated additional'), findsOneWidget);
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 1'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsNothing);
    expect(
      find.text('Refresh recommendations to verify prices before browsing.'),
      findsOneWidget,
    );

    await _tap(
      tester,
      find.widgetWithText(OutlinedButton, 'Refresh recommendations'),
    );
    await tester.pumpAndSettle();
    expect(find.text(r'NT$30 estimated additional'), findsNothing);
    expect(find.text('Unresolved recipe 1'), findsNothing);
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(find.text('Unresolved recipe 1'), findsOneWidget);
    expect(find.text(r'NT$24 known subtotal'), findsOneWidget);
    expect(confirmedCalls, 2);
    expect(browseCalls, 2);
  });

  testWidgets('unsigned browse rows stay hidden and confirmed meals remain', (
    tester,
  ) async {
    await _pumpPage(
      tester,
      (_) async => MockHttpClientAdapter.jsonResponse(
        _page(offset: 0, total: 1, confirmedPriceRevision: null),
      ),
      strictHandler: (_) async =>
          MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
    );
    await _tap(tester, find.text(_open));
    await tester.pumpAndSettle();
    expect(
      find.text('This server version can’t verify prices for browsing.'),
      findsOneWidget,
    );
    expect(find.text('Rice egg congee'), findsOneWidget);
    expect(find.text('Unresolved recipe 1'), findsNothing);
  });

  testWidgets(
    'browse cooldown blocks retries without marking strict results as an error',
    (tester) async {
      var calls = 0;
      final container = await _pumpPage(tester, (_) async {
        if (++calls == 1) {
          return MockHttpClientAdapter.jsonResponse(
            {},
            statusCode: 429,
            headers: {
              'retry-after': ['2'],
            },
          );
        }
        return MockHttpClientAdapter.jsonResponse(_page(offset: 0, total: 1));
      });
      await _tap(tester, find.text(_open));
      await tester.pumpAndSettle();
      final button = tester.widget<OutlinedButton>(
        find.widgetWithText(OutlinedButton, 'Retry in 2s'),
      );
      expect(button.onPressed, isNull);
      final state = container.read(recommendationsProvider);
      expect(state.isRateLimited, isTrue);
      expect(state.isSuccess, isTrue);
      await tester.pump(const Duration(seconds: 2));
      await _tap(tester, find.text('Retry browsing'));
      await tester.pumpAndSettle();
      expect(find.text('Unresolved recipe 1'), findsOneWidget);
      expect(calls, 2);
    },
  );
}
