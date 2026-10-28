import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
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
  test('Ordinary is default; modes separate cache and reset pages', () async {
    final requests = <Map>[];
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        final body = Map.of(options.data as Map);
        requests.add(body);
        final mode = body['search_mode'] ?? 'ordinary';
        return MockHttpClientAdapter.jsonResponse({
          ...mockRecommendationResponseJson,
          'requested_search_mode': mode,
          'applied_search_mode': mode,
          'experimental_status': mode == 'experimental'
              ? 'applied'
              : 'not_requested',
        });
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    container
        .read(constraintsProvider.notifier)
        .setCraving('crispy chicken with creamy sauce');
    final controller = container.read(recommendationsProvider.notifier);
    expect(
      container.read(recommendationsProvider).searchMode,
      SearchMode.ordinary,
    );
    await controller.fetchRecommendations();
    await controller.setSearchMode(SearchMode.experimental);
    expect(container.read(recommendationsProvider).visiblePage, 1);
    expect(
      container.read(recommendationsProvider).response!.appliedSearchMode,
      SearchMode.experimental,
    );
    await controller.setSearchMode(SearchMode.ordinary);
    expect(requests.length, 2);
    expect(requests.first.containsKey('search_mode'), isFalse);
    expect(requests.last['search_mode'], 'experimental');
    expect(requests.map((r) => r['craving']).toSet(), {
      'crispy chicken with creamy sauce',
    });
    container.invalidate(recommendationsProvider);
    expect(
      container.read(recommendationsProvider).searchMode,
      SearchMode.ordinary,
    );
  });

  test('late previous-mode result cannot replace the current result', () async {
    final ordinary = Completer<ResponseBody>();
    final started = Completer<void>();
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) {
        if ((options.data as Map)['search_mode'] == 'experimental') {
          return Future.value(
            MockHttpClientAdapter.jsonResponse({
              ...mockRecommendationResponseJson,
              'requested_search_mode': 'experimental',
              'applied_search_mode': 'experimental',
              'experimental_status': 'applied',
            }),
          );
        }
        started.complete();
        return ordinary.future;
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    final controller = container.read(recommendationsProvider.notifier);
    final pending = controller.fetchRecommendations();
    await started.future;
    await controller.setSearchMode(SearchMode.experimental);
    final current = container.read(recommendationsProvider).response;
    ordinary.complete(
      MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
    );
    await pending;
    expect(container.read(recommendationsProvider).response, same(current));
    expect(
      container.read(recommendationsProvider).searchMode,
      SearchMode.experimental,
    );
  });

  test(
    'older backend gets one safe fallback with clear applied-mode metadata',
    () async {
      final requests = <Map>[];
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          final body = Map.of(options.data as Map);
          requests.add(body);
          return body.containsKey('search_mode')
              ? MockHttpClientAdapter.jsonResponse({
                  'detail': [
                    {
                      'loc': ['body', 'search_mode'],
                      'type': 'extra_forbidden',
                      'msg': 'Extra inputs are not permitted',
                    },
                  ],
                }, statusCode: 422)
              : MockHttpClientAdapter.jsonResponse(
                  mockRecommendationResponseJson,
                );
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      await container
          .read(recommendationsProvider.notifier)
          .setSearchMode(SearchMode.experimental);
      final response = container.read(recommendationsProvider).response!;
      expect(requests.length, 2);
      expect(response.appliedSearchMode, SearchMode.ordinary);
      expect(response.experimentalMessage, contains('Ordinary'));
    },
  );

  test(
    'Experimental fallback is immediately retryable and mode errors stay isolated',
    () async {
      var calls = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          calls++;
          return MockHttpClientAdapter.jsonResponse({
            ...mockRecommendationResponseJson,
            'requested_search_mode': 'experimental',
            'applied_search_mode': calls == 1 ? 'ordinary' : 'experimental',
            'experimental_status': calls == 1 ? 'fallback' : 'applied',
            if (calls == 1) 'experimental_fallback_reason': 'loading',
          });
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      await controller.setSearchMode(SearchMode.experimental);
      expect(
        container.read(recommendationsProvider).response!.experimentalMessage,
        contains('Ordinary'),
      );
      await controller.fetchRecommendations();
      expect(calls, 2);
      expect(
        container.read(recommendationsProvider).response!.appliedSearchMode,
        SearchMode.experimental,
      );
      await controller.fetchRecommendations();
      expect(calls, 2);
    },
  );

  test('unrelated validation failure never retries as Ordinary', () async {
    var calls = 0;
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((_) async {
        calls++;
        return MockHttpClientAdapter.jsonResponse({
          'detail': [
            {
              'loc': ['body', 'budget'],
              'type': 'greater_than_equal',
              'msg': 'Invalid budget',
            },
          ],
        }, statusCode: 422);
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    await container
        .read(recommendationsProvider.notifier)
        .setSearchMode(SearchMode.experimental);
    expect(calls, 1);
    expect(container.read(recommendationsProvider).isError, isTrue);
    expect(
      container.read(recommendationsProvider).searchMode,
      SearchMode.experimental,
    );
  });

  test(
    'late previous-mode rate limit preserves current result and enforces cooldown',
    () async {
      final pending = Completer<ResponseBody>();
      final started = Completer<void>();
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if ((options.data as Map)['search_mode'] == 'experimental') {
            return MockHttpClientAdapter.jsonResponse({
              ...mockRecommendationResponseJson,
              'requested_search_mode': 'experimental',
              'applied_search_mode': 'experimental',
              'experimental_status': 'applied',
            });
          }
          started.complete();
          return pending.future;
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      final controller = container.read(recommendationsProvider.notifier);
      final old = controller.fetchRecommendations();
      await started.future;
      await controller.setSearchMode(SearchMode.experimental);
      final current = container.read(recommendationsProvider).response;
      pending.complete(
        ResponseBody.fromString(
          '{}',
          429,
          headers: {
            Headers.contentTypeHeader: [Headers.jsonContentType],
            'retry-after': ['2'],
          },
        ),
      );
      await old;
      expect(container.read(recommendationsProvider).response, same(current));
      expect(container.read(recommendationsProvider).isSuccess, isTrue);
      expect(container.read(recommendationsProvider).isRateLimited, isTrue);
    },
  );

  test('paging refuses batches after the applied mode changes', () async {
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        final offset = (options.data as Map)['offset'] as int;
        final original =
            mockRecommendationResponseJson['recommendations'] as List;
        return MockHttpClientAdapter.jsonResponse({
          ...mockRecommendationResponseJson,
          'total_feasible': 105,
          'catalog_revision': 'same-catalog',
          'recommendations': List.generate(
            offset == 0 ? 100 : 5,
            (i) => {
              ...Map<String, dynamic>.from(original.first as Map),
              'id': offset + i + 1,
            },
          ),
          'requested_search_mode': 'experimental',
          'applied_search_mode': offset == 0 ? 'experimental' : 'ordinary',
          'experimental_status': offset == 0 ? 'applied' : 'fallback',
        });
      });
    final container = ProviderContainer(
      overrides: [dioProvider.overrideWithValue(dio)],
    );
    addTearDown(container.dispose);
    final controller = container.read(recommendationsProvider.notifier);
    await controller.setSearchMode(SearchMode.experimental);
    await controller.goToPage(21);
    expect(container.read(recommendationsProvider).isStale, isTrue);
    expect(container.read(recommendationsProvider).visiblePage, 1);
    expect(container.read(recommendationsProvider).visibleMeals.first.id, 1);
  });

  for (final scale in [1.0, 2.0]) {
    testWidgets(
      'mode selector under craving stays usable at 320px scale $scale',
      (tester) async {
        tester.view.physicalSize = const Size(320, 1200);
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
              home: MediaQuery(
                data: MediaQueryData(
                  textScaler: TextScaler.linear(scale),
                  size: const Size(320, 1200),
                ),
                child: const Scaffold(
                  body: SingleChildScrollView(child: CravingInput()),
                ),
              ),
            ),
          ),
        );
        await tester.enterText(
          find.byKey(const ValueKey('craving_input')),
          'crispy chicken',
        );
        final selector = find.byKey(const ValueKey('search_mode_selector'));
        expect(
          tester.getTopLeft(selector).dy,
          greaterThan(
            tester
                .getBottomLeft(find.byKey(const ValueKey('craving_input')))
                .dy,
          ),
        );
        await tester.ensureVisible(find.text('Experimental'));
        await tester.tap(find.text('Experimental'));
        await tester.pumpAndSettle();
        expect(requests.single['search_mode'], 'experimental');
        expect(requests.single['craving'], 'crispy chicken');
        expect(tester.takeException(), isNull);
      },
    );
  }
}
