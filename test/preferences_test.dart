import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/auth/providers/auth_provider.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'test_helpers.dart';

class PreferenceServer {
  int account = 1;
  int writes = 0;
  bool failSave = false;
  bool failLoad = false;
  Map? recommendationPayload;
  final stored = <int, Map<String, dynamic>>{
    1: {
      'pantry': ['egg', 'rice'],
      'budget': 300,
      'restrictions': ['pork'],
    },
    2: {
      'pantry': ['apple'],
      'budget': 0,
      'restrictions': ['vegan'],
    },
  };
  late final dio = Dio()
    ..httpClientAdapter = MockHttpClientAdapter((options) async {
      if (options.path.endsWith('/ingredients')) {
        return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
      }
      if (options.path.endsWith('/recommendations')) {
        recommendationPayload = options.data as Map;
        return MockHttpClientAdapter.jsonResponse(
          mockRecommendationResponseJson,
        );
      }
      if (options.path.endsWith('/preferences')) {
        expect(options.headers['Authorization'], startsWith('Bearer '));
        if (options.method == 'PUT') {
          writes++;
          if (failSave) {
            return MockHttpClientAdapter.jsonResponse({}, statusCode: 503);
          }
          stored[account] = Map<String, dynamic>.from(options.data as Map);
        } else if (failLoad) {
          return MockHttpClientAdapter.jsonResponse({}, statusCode: 503);
        }
        return MockHttpClientAdapter.jsonResponse(stored[account]);
      }
      if (options.path.endsWith('/logout')) {
        return MockHttpClientAdapter.jsonResponse(null, statusCode: 204);
      }
      return MockHttpClientAdapter.jsonResponse({
        ...mockSession,
        'customer': {...mockCustomer, 'id': account},
      });
    });
}

Future<ProviderContainer> start(PreferenceServer server) async {
  final container = ProviderContainer(
    overrides: [
      dioProvider.overrideWithValue(server.dio),
      sessionStoreProvider.overrideWithValue(MemorySessionStore('saved')),
    ],
  );
  addTearDown(container.dispose);
  final controller = container.read(authProvider.notifier);
  await controller.bootstrap();
  return container;
}

void main() {
  test(
    'explicit null budget restores, persists, and reaches recommendations',
    () async {
      final server = PreferenceServer();
      server.stored[1]!['budget'] = null;
      final container = await start(server);
      expect(container.read(constraintsProvider).budget, isNull);
      container.read(constraintsProvider.notifier).toggleRestriction('egg');
      await Future<void>.delayed(const Duration(milliseconds: 600));
      expect(server.stored[1]!['budget'], isNull);
      await container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations();
      expect(server.recommendationPayload!.containsKey('budget'), isTrue);
      expect(server.recommendationPayload!['budget'], isNull);
    },
  );
  test(
    'restores pantry, budget and restrictions; meal request uses restored values',
    () async {
      final server = PreferenceServer();
      final container = await start(server);
      expect(container.read(pantryProvider), {'egg', 'rice'});
      expect(container.read(constraintsProvider).budget, 300);
      expect(container.read(constraintsProvider).restrictions, {'pork'});
      await container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations();
      expect(
        server.recommendationPayload!['available_ingredients'],
        unorderedEquals(['egg', 'rice']),
      );
      expect(server.recommendationPayload!['budget'], 300);
      expect(server.recommendationPayload!['restrictions'], ['pork']);
      expect(server.writes, 0);
    },
  );
  test(
    'debounces edits and restores saved setup in a fresh app container',
    () async {
      final server = PreferenceServer();
      final container = await start(server);
      container.read(pantryProvider.notifier).toggle('onion');
      container.read(constraintsProvider.notifier).setBudget(500);
      container.read(constraintsProvider.notifier).toggleRestriction('egg');
      expect(server.writes, 0);
      await Future<void>.delayed(const Duration(milliseconds: 850));
      expect(server.writes, 1);
      final restarted = await start(server);
      expect(restarted.read(pantryProvider), {'egg', 'onion', 'rice'});
      expect(restarted.read(constraintsProvider).budget, 500);
      expect(restarted.read(constraintsProvider).restrictions, {'pork', 'egg'});
    },
  );
  test(
    'logout flushes changes, clears private memory, retains setup and isolates accounts',
    () async {
      final server = PreferenceServer();
      final container = await start(server);
      final controller = container.read(authProvider.notifier);
      container.read(constraintsProvider.notifier).setBudget(1000);
      await container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations();
      await controller.logout();
      expect(server.stored[1]!['budget'], 1000);
      expect(container.read(pantryProvider), isEmpty);
      expect(container.read(recommendationsProvider).isInitial, isTrue);
      server.account = 2;
      await controller.signIn(
        email: 'second@example.com',
        password: 'test passphrase',
      );
      expect(container.read(pantryProvider), {'apple'});
      expect(container.read(constraintsProvider).budget, 0);
      expect(container.read(constraintsProvider).restrictions, {'vegan'});
      await controller.logout();
      server.account = 1;
      await controller.signIn(
        email: 'first@example.com',
        password: 'test passphrase',
      );
      expect(container.read(constraintsProvider).budget, 1000);
    },
  );
  test(
    'save failure keeps edits, reports error, and explicit retry succeeds',
    () async {
      final server = PreferenceServer()..failSave = true;
      final container = await start(server);
      container.read(constraintsProvider.notifier).setBudget(0);
      await container.read(authProvider.notifier).flushPreferences();
      expect(container.read(authProvider).preferenceError, isNotNull);
      expect(container.read(constraintsProvider).budget, 0);
      expect(server.stored[1]!['budget'], 300);
      server.failSave = false;
      await container.read(authProvider.notifier).flushPreferences();
      expect(container.read(authProvider).preferenceError, isNull);
      expect(server.stored[1]!['budget'], 0);
    },
  );
  test(
    'failed load allows private UI but cannot overwrite saved preferences',
    () async {
      final server = PreferenceServer()..failLoad = true;
      final container = await start(server);
      expect(container.read(authProvider).bootstrapError, isNull);
      expect(container.read(authProvider).customer, isNotNull);
      expect(container.read(authProvider).preferenceWarning, isNotNull);
      container.read(constraintsProvider.notifier).setBudget(0);
      await container.read(authProvider.notifier).flushPreferences();
      expect(server.writes, 0);
      server.failLoad = false;
      await container.read(authProvider.notifier).reloadPreferences();
      expect(container.read(constraintsProvider).budget, 300);
    },
  );
  for (final invalid in [
    {
      'pantry': ['unknown'],
      'budget': 100,
      'restrictions': [],
    },
    {'pantry': [], 'budget': -1, 'restrictions': []},
    {
      'pantry': [],
      'budget': 100,
      'restrictions': ['uncontrolled'],
    },
    {'pantry': 'rice', 'budget': 100, 'restrictions': []},
  ]) {
    test('malformed stored preferences fail safely: $invalid', () async {
      final server = PreferenceServer();
      server.stored[1] = invalid;
      final container = await start(server);
      expect(container.read(authProvider).bootstrapError, isNull);
      expect(container.read(authProvider).customer, isNotNull);
      expect(container.read(authProvider).preferenceWarning, isNotNull);
      expect(container.read(pantryProvider), isEmpty);
      expect(container.read(constraintsProvider).budget, 100);
      expect(server.writes, 0);
    });
  }
}
