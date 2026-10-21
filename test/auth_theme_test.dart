import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/modules/auth/providers/auth_provider.dart';
import 'package:cravewise/modules/auth/services/auth_service.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/shared/layouts/app_scaffold.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:cravewise/shared/widgets/grain_background.dart';
import 'package:cravewise/shared/widgets/scroll_index_list.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

Dio mockDio(
  Future<ResponseBody> Function(RequestOptions) handler, {
  bool mockCatalog = true,
}) => Dio()
  ..httpClientAdapter = MockHttpClientAdapter.withPreferences(
    handler,
    mockCatalog: mockCatalog,
  );

Future<void> phone(WidgetTester tester, {double width = 390}) async {
  tester.view.physicalSize = Size(width, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
}

Future<void> pumpApp(
  WidgetTester tester,
  Dio dio,
  MemorySessionStore store,
) async {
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
}

Future<void> fillLogin(WidgetTester tester) async {
  await tester.enterText(
    find.byKey(const ValueKey('auth_email')),
    'alex@example.com',
  );
  await tester.enterText(
    find.byKey(const ValueKey('auth_password')),
    'test passphrase only',
  );
  await tester.ensureVisible(find.byKey(const ValueKey('auth_submit')));
  await tester.tap(find.byKey(const ValueKey('auth_submit')));
  await tester.pumpAndSettle();
}

void main() {
  test(
    'bootstrap rotates only stored refresh token and concurrent expired calls share one rotation',
    () async {
      final store = MemorySessionStore('old-refresh');
      var refreshes = 0;
      var failAccess = false;
      final pending = Completer<ResponseBody>();
      final dio = mockDio((options) async {
        if (options.path.endsWith('/refresh')) {
          refreshes++;
          expect((options.data as Map).keys, ['refresh_token']);
          if (refreshes == 1) {
            return MockHttpClientAdapter.jsonResponse(mockSession);
          }
          return pending.future;
        }
        expect(options.headers['Authorization'], 'Bearer test-access');
        return MockHttpClientAdapter.jsonResponse(
          mockCustomer,
          statusCode: failAccess ? 401 : 200,
        );
      });
      final service = AuthService(dio, store);
      expect((await service.bootstrap())!.name, 'Alex');
      expect(store.token, 'test-refresh');
      failAccess = true;
      final first = service.currentCustomer();
      final second = service.updateName('Alex');
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(refreshes, 2);
      failAccess = false;
      pending.complete(MockHttpClientAdapter.jsonResponse(mockSession));
      expect((await first).id, 1);
      expect((await second).id, 1);
    },
  );

  test(
    'invalid refresh clears storage; temporary unavailability retains it for retry',
    () async {
      for (final status in [401, 503]) {
        final store = MemorySessionStore('old-refresh');
        final service = AuthService(
          mockDio(
            (_) async =>
                MockHttpClientAdapter.jsonResponse({}, statusCode: status),
          ),
          store,
        );
        if (status == 401) {
          expect(await service.bootstrap(), isNull);
          expect(store.token, isNull);
        } else {
          await expectLater(service.bootstrap(), throwsA(isA<AuthFailure>()));
          expect(store.token, 'old-refresh');
        }
      }
    },
  );

  test(
    'logout clears private session state and retains the catalog cache',
    () async {
      var reads = 0;
      final store = MemorySessionStore('stored-refresh');
      final container = ProviderContainer(
        overrides: [
          sessionStoreProvider.overrideWithValue(store),
          dioProvider.overrideWithValue(
            mockDio((options) async {
              if (options.path.endsWith('/refresh')) {
                return MockHttpClientAdapter.jsonResponse(mockSession);
              }
              if (options.path.endsWith('/ingredients')) {
                reads++;
                return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
              }
              if (options.path.endsWith('/logout')) {
                return MockHttpClientAdapter.jsonResponse(
                  null,
                  statusCode: 204,
                );
              }
              return MockHttpClientAdapter.jsonResponse(
                mockRecommendationResponseJson,
              );
            }, mockCatalog: false),
          ),
        ],
      );
      addTearDown(container.dispose);
      final controller = container.read(authProvider.notifier);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(container.read(authProvider).customer?.id, 1);
      await container.read(pantryCatalogProvider.future);
      container.read(pantryProvider.notifier).toggle('rice');
      container.read(constraintsProvider.notifier).setBudget(1000);
      await container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations();
      await controller.logout();
      expect(store.token, isNull);
      expect(container.read(authProvider).customer, isNull);
      expect(container.read(pantryProvider), isEmpty);
      expect(container.read(constraintsProvider).budget, 100);
      expect(container.read(recommendationsProvider).isInitial, isTrue);
      await container.read(pantryCatalogProvider.future);
      expect(reads, 1);
    },
  );

  test(
    'logout waits for rotation and revokes the newly issued token',
    () async {
      final store = MemorySessionStore('old-refresh');
      final rotation = Completer<ResponseBody>();
      final started = Completer<void>();
      var refreshes = 0;
      var revoked = false;
      final service = AuthService(
        mockDio((options) async {
          if (options.path.endsWith('/refresh')) {
            if (++refreshes == 1) {
              return MockHttpClientAdapter.jsonResponse(mockSession);
            }
            started.complete();
            return rotation.future;
          }
          if (options.path.endsWith('/logout')) {
            expect(options.data['refresh_token'], 'rotated-refresh');
            revoked = true;
            return MockHttpClientAdapter.jsonResponse(null, statusCode: 204);
          }
          return MockHttpClientAdapter.jsonResponse({}, statusCode: 401);
        }),
        store,
      );
      await service.bootstrap();
      final account = service.currentCustomer();
      final accountFailure = expectLater(account, throwsA(isA<AuthFailure>()));
      await started.future;
      final logout = service.logout();
      expect(revoked, isFalse);
      rotation.complete(
        MockHttpClientAdapter.jsonResponse({
          ...mockSession,
          'refresh_token': 'rotated-refresh',
        }),
      );
      await accountFailure;
      expect(await logout, isTrue);
      expect(revoked, isTrue);
      expect(store.token, isNull);
    },
  );

  test(
    'a late profile response cannot restore an account after logout',
    () async {
      final profile = Completer<ResponseBody>();
      final store = MemorySessionStore('old-refresh');
      final container = ProviderContainer(
        overrides: [
          sessionStoreProvider.overrideWithValue(store),
          dioProvider.overrideWithValue(
            mockDio((options) async {
              if (options.path.endsWith('/refresh')) {
                return MockHttpClientAdapter.jsonResponse(mockSession);
              }
              if (options.path.endsWith('/logout')) {
                return MockHttpClientAdapter.jsonResponse(
                  null,
                  statusCode: 204,
                );
              }
              return profile.future;
            }),
          ),
        ],
      );
      addTearDown(container.dispose);
      final controller = container.read(authProvider.notifier);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(container.read(authProvider).customer?.id, 1);
      final load = controller.loadCustomer();
      await controller.logout();
      profile.complete(MockHttpClientAdapter.jsonResponse(mockCustomer));
      await load;
      expect(container.read(authProvider).customer, isNull);
      expect(store.token, isNull);
    },
  );

  testWidgets(
    'landing, invalid login, incorrect credentials and successful login preserve form values',
    (tester) async {
      await phone(tester, width: 320);
      var calls = 0;
      final store = MemorySessionStore();
      await pumpApp(
        tester,
        mockDio((options) async {
          calls++;
          expect(options.path, '/api/v1/auth/login');
          return MockHttpClientAdapter.jsonResponse(
            calls == 1 ? {} : mockSession,
            statusCode: calls == 1 ? 401 : 200,
          );
        }),
        store,
      );
      expect(find.text('Good Food\nStarts with What You Have'), findsOneWidget);
      await tester.ensureVisible(find.text('Sign in'));
      await tester.tap(find.text('Sign in'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const ValueKey('auth_submit')));
      await tester.tap(find.byKey(const ValueKey('auth_submit')));
      await tester.pumpAndSettle();
      expect(find.text('Enter a valid email.'), findsOneWidget);
      expect(calls, 0);
      await fillLogin(tester);
      expect(find.text('Email or password is incorrect.'), findsOneWidget);
      expect(
        tester
            .widget<TextFormField>(find.byKey(const ValueKey('auth_email')))
            .controller!
            .text,
        'alex@example.com',
      );
      expect(
        tester
            .widget<TextFormField>(find.byKey(const ValueKey('auth_password')))
            .controller!
            .text,
        'test passphrase only',
      );
      await tester.tap(find.byKey(const ValueKey('auth_submit')));
      await tester.pumpAndSettle();
      expect(find.text('Alex'), findsOneWidget);
      expect(store.token, 'test-refresh');
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('signup sends minimum customer data and validates its password', (
    tester,
  ) async {
    await phone(tester, width: 360);
    var calls = 0;
    await pumpApp(
      tester,
      mockDio((options) async {
        calls++;
        expect(options.path, '/api/v1/auth/register');
        expect((options.data as Map).keys.toSet(), {
          'name',
          'email',
          'password',
        });
        return MockHttpClientAdapter.jsonResponse(mockSession, statusCode: 201);
      }),
      MemorySessionStore(),
    );
    await tester.ensureVisible(find.text('Get started'));
    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('auth_name')), 'Alex');
    await tester.enterText(
      find.byKey(const ValueKey('auth_email')),
      'alex@example.com',
    );
    await tester.enterText(
      find.byKey(const ValueKey('auth_password')),
      'short',
    );
    await tester.ensureVisible(find.byKey(const ValueKey('auth_submit')));
    await tester.tap(find.byKey(const ValueKey('auth_submit')));
    await tester.pumpAndSettle();
    expect(find.text('Use at least 8 characters.'), findsOneWidget);
    expect(calls, 0);
    await tester.enterText(
      find.byKey(const ValueKey('auth_password')),
      'test passphrase only',
    );
    await tester.tap(find.byKey(const ValueKey('auth_submit')));
    await tester.pumpAndSettle();
    expect(find.text('Alex'), findsOneWidget);
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'session bootstrap stays on loading view until validated then enters Home',
    (tester) async {
      final pending = Completer<ResponseBody>();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(mockDio((_) => pending.future)),
            sessionStoreProvider.overrideWithValue(
              MemorySessionStore('saved-refresh'),
            ),
          ],
          child: const CraveWiseApp(),
        ),
      );
      await tester.pump();
      expect(find.text('Restoring your session…'), findsOneWidget);
      expect(find.text('Good Food\nStarts with What You Have'), findsNothing);
      pending.complete(MockHttpClientAdapter.jsonResponse(mockSession));
      await tester.pumpAndSettle();
      expect(find.text('Alex'), findsOneWidget);
    },
  );

  testWidgets(
    'invalid stored session returns to landing; bootstrap outage offers retry',
    (tester) async {
      var status = 503;
      final store = MemorySessionStore('saved-refresh');
      await pumpApp(
        tester,
        mockDio(
          (_) async =>
              MockHttpClientAdapter.jsonResponse({}, statusCode: status),
        ),
        store,
      );
      expect(find.text('Retry session'), findsOneWidget);
      expect(store.token, 'saved-refresh');
      status = 401;
      await tester.tap(find.text('Retry session'));
      await tester.pumpAndSettle();
      expect(find.text('Good Food\nStarts with What You Have'), findsOneWidget);
      expect(store.token, isNull);
    },
  );

  testWidgets('central route guard prevents anonymous private pages', (
    tester,
  ) async {
    await pumpApp(
      tester,
      mockDio((_) async => throw StateError('No request expected')),
      MemorySessionStore(),
    );
    final context = tester.element(
      find.text('Good Food\nStarts with What You Have'),
    );
    Navigator.pushNamed(context, AppRoutes.pantry);
    await tester.pumpAndSettle();
    expect(find.text('Your ingredients'), findsNothing);
    expect(find.text('Good Food\nStarts with What You Have'), findsOneWidget);
  });

  testWidgets(
    'Settings updates name and logs out at narrow width; nav shares textured ground',
    (tester) async {
      await phone(tester, width: 320);
      var name = 'Alex';
      final store = MemorySessionStore('saved-refresh');
      await pumpApp(
        tester,
        mockDio((options) async {
          if (options.path.endsWith('/refresh')) {
            return MockHttpClientAdapter.jsonResponse(mockSession);
          }
          if (options.path.endsWith('/logout')) {
            return MockHttpClientAdapter.jsonResponse(null, statusCode: 204);
          }
          if (options.method == 'PATCH') {
            name = (options.data as Map)['name'] as String;
          }
          return MockHttpClientAdapter.jsonResponse({
            ...mockCustomer,
            'name': name,
          });
        }),
        store,
      );
      final nav = find.byType(NavigationBar);
      expect(
        find.ancestor(of: nav, matching: find.byType(GrainBackground)),
        findsOneWidget,
      );
      expect(
        Theme.of(tester.element(nav)).navigationBarTheme.backgroundColor,
        Colors.transparent,
      );
      expect(
        Theme.of(tester.element(nav)).navigationBarTheme.surfaceTintColor,
        Colors.transparent,
      );
      await tester.tap(find.byTooltip('Settings'));
      await tester.pumpAndSettle();
      expect(find.text('alex@example.com'), findsOneWidget);
      expect(find.text('Change password'), findsOneWidget);
      await tester.enterText(
        find.byKey(const ValueKey('settings_name')),
        'Mei',
      );
      await tester.ensureVisible(find.text('Save name'));
      await tester.tap(find.text('Save name'));
      await tester.pumpAndSettle();
      expect(find.text('Your name has been updated.'), findsOneWidget);
      await tester.ensureVisible(find.text('Log out'));
      await tester.tap(find.text('Log out'));
      await tester.pumpAndSettle();
      expect(find.text('Good Food\nStarts with What You Have'), findsOneWidget);
      expect(store.token, isNull);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'refresh failure in Settings clears session and returns gracefully to auth',
    (tester) async {
      var initial = true;
      await pumpApp(
        tester,
        mockDio((options) async {
          if (options.path.endsWith('/refresh') && initial) {
            initial = false;
            return MockHttpClientAdapter.jsonResponse(mockSession);
          }
          return MockHttpClientAdapter.jsonResponse({}, statusCode: 401);
        }),
        MemorySessionStore('saved-refresh'),
      );
      await tester.tap(find.byTooltip('Settings'));
      await tester.pumpAndSettle();
      expect(find.text('Good Food\nStarts with What You Have'), findsOneWidget);
      expect(find.textContaining('session has expired'), findsOneWidget);
    },
  );

  testWidgets('auth screens remain usable at 320, 360, 390 and 430px', (
    tester,
  ) async {
    for (final width in [320.0, 360.0, 390.0, 430.0]) {
      tester.view.physicalSize = Size(width, 844);
      tester.view.devicePixelRatio = 1;
      await pumpApp(
        tester,
        mockDio((_) async => MockHttpClientAdapter.jsonResponse(mockSession)),
        MemorySessionStore(),
      );
      await tester.ensureVisible(find.text('Get started'));
      await tester.tap(find.text('Get started'));
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const ValueKey('auth_submit')));
      expect(
        tester.getSize(find.byKey(const ValueKey('auth_submit'))).width,
        lessThanOrEqualTo(width),
      );
      expect(find.byType(GrainBackground), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
    }
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets(
    'both shared index navigators stay one row at phone widths and 20 pages',
    (tester) async {
      for (final width in [320.0, 360.0, 390.0]) {
        for (final pageSize in [15, 5]) {
          tester.view.physicalSize = Size(width, 844);
          tester.view.devicePixelRatio = 1;
          await tester.pumpWidget(
            MaterialApp(
              theme: AppTheme.light,
              home: ProviderScope(
                child: AppScaffold(
                  currentRoute: AppRoutes.pantry,
                  eyebrow: 'Test',
                  title: 'Index',
                  subtitle: '',
                  children: [
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 18),
                      child: ScrollIndexList(
                        key: UniqueKey(),
                        pageSize: pageSize,
                        maxHeight: 160,
                        children: List.generate(
                          pageSize * 20,
                          (i) => SizedBox(height: 40, child: Text('Item $i')),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          );
          await tester.pumpAndSettle();
          await tester.ensureVisible(
            find.byKey(const ValueKey('index_navigation_row')),
          );
          for (var position = 0; position < 2; position++) {
            final previous = find.byTooltip('Previous page');
            final next = find.byTooltip('Next page');
            expect(
              (tester.getCenter(previous).dy - tester.getCenter(next).dy).abs(),
              lessThan(1),
            );
            final row = find.byKey(const ValueKey('index_navigation_row'));
            expect(tester.getSize(row).height, lessThanOrEqualTo(48));
            final pageButtons = find.descendant(
              of: row,
              matching: find.byType(TextButton),
            );
            for (final element in pageButtons.evaluate()) {
              expect(
                (tester.getCenter(find.byWidget(element.widget)).dy -
                        tester.getCenter(next).dy)
                    .abs(),
                lessThan(1),
              );
            }
            if (position == 0) {
              await tester.drag(
                find.byKey(const ValueKey('indexed_scroll')),
                const Offset(0, -1800),
              );
              await tester.pumpAndSettle();
            }
          }
          expect(tester.takeException(), isNull);
        }
      }
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    },
  );
}
