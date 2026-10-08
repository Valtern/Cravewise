import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  test(
    'all catalog pages, back cache, stale inputs and refresh are independent',
    () async {
      final offsets = <int>[];
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          final offset = (options.data as Map)['offset'] as int;
          offsets.add(offset);
          return MockHttpClientAdapter.jsonResponse({
            ...mockRecommendationResponseJson,
            'total_feasible': 266,
            'recommendations': [
              for (var i = offset; i < (offset + 100).clamp(0, 266); i++)
                <String, dynamic>{
                  ...Map<String, dynamic>.from(
                    (mockRecommendationResponseJson['recommendations'] as List)
                            .first
                        as Map,
                  ),
                  'id': i + 1,
                  'name': 'Recipe $i',
                },
            ],
          });
        });
      final container = ProviderContainer(
        overrides: [dioProvider.overrideWithValue(dio)],
      );
      addTearDown(container.dispose);
      container.read(constraintsProvider.notifier).setNoLimit();
      final controller = container.read(recommendationsProvider.notifier);
      final ids = <int>{};
      for (final offset in [0, 100, 200]) {
        await controller.fetchRecommendations(offset: offset);
        final state = container.read(recommendationsProvider);
        expect(state.pageOffset, offset);
        expect(state.isStale, isFalse);
        ids.addAll(state.response!.recommendations.map((r) => r.id));
        expect(state.response!.recommendations.length, lessThanOrEqualTo(100));
      }
      expect(ids.length, 266);
      await controller.fetchRecommendations(offset: 100);
      expect(offsets, [0, 100, 200]);
      container.read(constraintsProvider.notifier).setBudget(100);
      expect(container.read(recommendationsProvider).isStale, isTrue);
      await controller.fetchRecommendations();
      expect(container.read(recommendationsProvider).pageOffset, 0);
      expect(offsets, [0, 100, 200, 0]);
      await controller.fetchRecommendations(force: true);
      expect(offsets, [0, 100, 200, 0, 0]);
    },
  );
}
