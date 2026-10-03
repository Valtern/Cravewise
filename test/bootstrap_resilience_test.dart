import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/modules/auth/providers/auth_provider.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/modules/auth/services/auth_service.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  test('remote logout failure still clears local session material', () async {
    final store = MemorySessionStore('stored');
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter(
        (options) async => MockHttpClientAdapter.jsonResponse(
          options.path.endsWith('/logout') ? {} : mockSession,
          statusCode: options.path.endsWith('/logout') ? 503 : 200,
        ),
      );
    final service = AuthService(dio, store);
    await service.bootstrap();
    expect(await service.logout(), isFalse);
    expect(store.token, isNull);
  });
  for (final failure in ['404', '503', 'timeout', 'network']) {
    test('valid stored session survives preference $failure', () async {
      final store = MemorySessionStore('stored');
      var writes = 0;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if (options.path.endsWith('/preferences')) {
            if (options.method == 'PUT') writes++;
            if (failure == 'timeout' || failure == 'network') {
              throw DioException(
                requestOptions: options,
                type: failure == 'timeout'
                    ? DioExceptionType.receiveTimeout
                    : DioExceptionType.connectionError,
              );
            }
            return MockHttpClientAdapter.jsonResponse(
              {},
              statusCode: int.parse(failure),
            );
          }
          return MockHttpClientAdapter.jsonResponse(mockSession);
        });
      final container = ProviderContainer(
        overrides: [
          dioProvider.overrideWithValue(dio),
          sessionStoreProvider.overrideWithValue(store),
        ],
      );
      addTearDown(container.dispose);
      final controller = container.read(authProvider.notifier);
      await controller.bootstrap();
      final auth = container.read(authProvider);
      expect(auth.customer?.id, 1);
      expect(auth.bootstrapError, isNull);
      expect(auth.bootstrapping, isFalse);
      expect(auth.preferenceWarning, isNotNull);
      if (failure == '404') {
        expect(auth.preferenceWarning, contains('current service version'));
      }
      expect(store.token, isNotNull);
      container.read(constraintsProvider.notifier).setBudget(0);
      await controller.flushPreferences();
      expect(writes, 0);
    });
  }

  test(
    'preference 401 with exhausted rotation clears invalid session',
    () async {
      var rotations = 0;
      final store = MemorySessionStore('stored');
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if (options.path.endsWith('/refresh')) {
            rotations++;
            return MockHttpClientAdapter.jsonResponse(
              mockSession,
              statusCode: rotations == 1 ? 200 : 401,
            );
          }
          return MockHttpClientAdapter.jsonResponse({}, statusCode: 401);
        });
      final container = ProviderContainer(
        overrides: [
          dioProvider.overrideWithValue(dio),
          sessionStoreProvider.overrideWithValue(store),
        ],
      );
      addTearDown(container.dispose);
      await container.read(authProvider.notifier).bootstrap();
      expect(container.read(authProvider).customer, isNull);
      expect(container.read(authProvider).bootstrapError, isNull);
      expect(store.token, isNull);
      expect(container.read(pantryProvider), isEmpty);
    },
  );

  testWidgets('bootstrap error exposes offline local sign-out escape', (
    tester,
  ) async {
    final store = MemorySessionStore('stored');
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter(
        (options) async =>
            MockHttpClientAdapter.jsonResponse({}, statusCode: 503),
      );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          dioProvider.overrideWithValue(dio),
          sessionStoreProvider.overrideWithValue(store),
        ],
        child: const CraveWiseApp(),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Retry session'), findsOneWidget);
    await tester.tap(find.text('Sign out on this device'));
    await tester.pumpAndSettle();
    expect(find.text('Get started'), findsOneWidget);
    expect(store.token, isNull);
  });

  test(
    'late refresh cannot restore auth material after local escape',
    () async {
      final response = Completer<ResponseBody>();
      final requested = Completer<void>();
      final store = MemorySessionStore('stored');
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if (!requested.isCompleted) requested.complete();
          return response.future;
        });
      final container = ProviderContainer(
        overrides: [
          dioProvider.overrideWithValue(dio),
          sessionStoreProvider.overrideWithValue(store),
        ],
      );
      addTearDown(container.dispose);
      final controller = container.read(authProvider.notifier);
      await requested.future;
      await controller.signOutOnDevice();
      response.complete(MockHttpClientAdapter.jsonResponse(mockSession));
      await Future<void>.delayed(const Duration(milliseconds: 30));
      expect(store.token, isNull);
      expect(container.read(authProvider).customer, isNull);
      expect(container.read(authProvider).bootstrapError, isNull);
    },
  );
}
