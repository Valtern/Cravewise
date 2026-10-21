import 'dart:async';

import 'package:cravewise/modules/auth/pages/email_code_page.dart';
import 'package:cravewise/modules/auth/services/auth_service.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/modules/auth/widgets/account_security_panel.dart';
import 'package:cravewise/modules/updates/models/app_release.dart';
import 'package:cravewise/modules/updates/providers/client_policy_provider.dart';
import 'package:cravewise/modules/updates/services/update_service.dart';
import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/main.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

class FingerprintStore extends MemorySessionStore
    implements FingerprintSessionStore {
  FingerprintStore() : super('locked-refresh');
  bool enabled = true;
  bool supported = true;
  bool locked = true;
  bool refuse = false;
  int? owner = 1;
  String? credentialId = 'saved-device-id';
  String? deviceToken = 'locked-device-token';
  @override
  Future<String?> read() async {
    if (enabled && locked) throw const FingerprintLocked();
    return token;
  }

  @override
  Future<bool> fingerprintSupported() async => supported;
  @override
  Future<bool> fingerprintEnabled() async => enabled;
  @override
  Future<String> unlockFingerprint() async {
    if (!supported || refuse) throw const FingerprintLocked();
    locked = false;
    return deviceToken!;
  }

  @override
  Future<void> enableFingerprint(
    String value, {
    required int customerId,
    required String credentialId,
  }) async {
    enabled = true;
    deviceToken = value;
    owner = customerId;
    this.credentialId = credentialId;
  }

  @override
  Future<int?> fingerprintCustomerId() async => owner;
  @override
  Future<String?> fingerprintCredentialId() async => credentialId;
  @override
  Future<void> replaceFingerprint(
    String value, {
    required int customerId,
    required String credentialId,
  }) => enableFingerprint(
    value,
    customerId: customerId,
    credentialId: credentialId,
  );
  @override
  Future<void> lock() async {
    locked = true;
    token = null;
  }

  @override
  Future<void> disableFingerprint(String value) async {
    enabled = false;
    token = value;
  }

  @override
  Future<void> clear() async {
    enabled = false;
    locked = true;
    owner = null;
    credentialId = null;
    deviceToken = null;
    await super.clear();
  }
}

class PolicyUpdates extends UpdateService {
  @override
  bool get supported => true;
  @override
  Future<InstalledApp> installedApp() async =>
      const InstalledApp(version: '0.7.6', versionCode: 25);
}

class DelayedSecurityService extends AuthService {
  DelayedSecurityService() : super(Dio(), MemorySessionStore());
  final pending = Completer<Map<String, dynamic>>();
  bool enabled = true;
  @override
  Future<bool> fingerprintSupported() async => true;
  @override
  Future<bool> fingerprintEnabled() async => enabled;
  @override
  Future<Map<String, dynamic>> capabilities() => pending.future;
  @override
  Future<void> setFingerprint(bool value) async {
    enabled = value;
  }
}

Dio mock(Future<ResponseBody> Function(RequestOptions) handler) =>
    Dio()..httpClientAdapter = MockHttpClientAdapter(handler);

void main() {
  testWidgets(
    'signup verifies email before accepting a session and accepts eight-character password',
    (tester) async {
      final store = MemorySessionStore();
      var starts = 0;
      var finishes = 0;
      final dio = mock((options) async {
        if (options.path.endsWith('/capabilities')) {
          return MockHttpClientAdapter.jsonResponse({
            'email_available': true,
            'registration_verification_required': true,
          });
        }
        if (options.path.endsWith('/registration/start')) {
          starts++;
          expect((options.data as Map)['password'], '12345678');
          return MockHttpClientAdapter.jsonResponse({
            'challenge_id': 'test-proof',
            'resend_after': 120,
            'expires_in': 600,
            'message': 'Check your email.',
          }, statusCode: 202);
        }
        if (options.path.endsWith('/registration/finish')) {
          finishes++;
          expect((options.data as Map)['code'], '12345678');
          return MockHttpClientAdapter.jsonResponse(
            mockSession,
            statusCode: 201,
          );
        }
        if (options.path.endsWith('/preferences')) {
          return MockHttpClientAdapter.jsonResponse({
            'pantry': [],
            'budget': null,
            'restrictions': [],
          });
        }
        if (options.path.endsWith('/ingredients')) {
          return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
        }
        throw StateError('Unexpected API path: ${options.path}');
      });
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
        '12345678',
      );
      await tester.ensureVisible(find.byKey(const ValueKey('auth_submit')));
      await tester.tap(find.byKey(const ValueKey('auth_submit')));
      await tester.pumpAndSettle();
      expect(starts, 1);
      expect(store.token, isNull);
      await tester.enterText(
        find.byKey(const ValueKey('email_code')),
        '12345678',
      );
      await tester.ensureVisible(
        find.widgetWithText(FilledButton, 'Confirm code'),
      );
      await tester.tap(find.widgetWithText(FilledButton, 'Confirm code'));
      await tester.pumpAndSettle();
      expect(finishes, 1);
      expect(store.token, 'test-refresh');
      expect(find.text('Alex'), findsOneWidget);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
  test(
    'fingerprint lock withholds token; unlock still refreshes at server and honors revocation',
    () async {
      final store = FingerprintStore();
      var calls = 0;
      var revoked = false;
      final service = AuthService(
        mock((options) async {
          calls++;
          expect(
            options.path,
            anyOf('/api/v1/auth/refresh', '/api/v1/auth/fingerprint/login'),
          );
          return MockHttpClientAdapter.jsonResponse(
            revoked ? {} : mockSession,
            statusCode: revoked ? 401 : 200,
          );
        }),
        store,
      );
      await expectLater(service.bootstrap(), throwsA(isA<FingerprintLocked>()));
      expect(calls, 0);
      store.refuse = true;
      await expectLater(
        service.unlockFingerprint(),
        throwsA(isA<AuthFailure>()),
      );
      expect(calls, 0);
      store.refuse = false;
      expect((await service.unlockFingerprint()).id, 1);
      expect(store.token, 'test-refresh');
      revoked = true;
      expect(await service.bootstrap(), isNull);
      expect(store.token, isNull);
      expect(store.enabled, isFalse);
      expect(service.expiryNotice, contains('expired'));
    },
  );

  test(
    'explicit logout retains fingerprint login and same-account password sign-in renews its credential',
    () async {
      final store = FingerprintStore();
      final paths = <String>[];
      final service = AuthService(
        mock((options) async {
          paths.add(options.path);
          if (options.path.endsWith('/fingerprint/enroll')) {
            expect((options.data as Map)['credential_id'], 'saved-device-id');
            return MockHttpClientAdapter.jsonResponse({
              'device_token': 'renewed-device-token',
              'credential_id': 'renewed-id',
            });
          }
          return MockHttpClientAdapter.jsonResponse(mockSession);
        }),
        store,
      );
      await service.unlockFingerprint();
      await service.logout();
      expect(store.enabled, isTrue);
      expect(store.token, isNull);
      expect(store.deviceToken, 'locked-device-token');
      await expectLater(service.bootstrap(), throwsA(isA<FingerprintLocked>()));
      expect((await service.unlockFingerprint()).id, 1);
      await service.logout();
      await service.signIn(email: 'alex@example.com', password: '12345678');
      expect(store.enabled, isTrue);
      expect(store.deviceToken, 'renewed-device-token');
      expect(store.token, 'test-refresh');
      expect(paths.where((p) => p.endsWith('/fingerprint/login')).length, 2);
    },
  );

  test(
    'password sign-in to a different account cannot rebind saved fingerprint login',
    () async {
      final store = FingerprintStore()..owner = 99;
      final paths = <String>[];
      final service = AuthService(
        mock((options) async {
          paths.add(options.path);
          return MockHttpClientAdapter.jsonResponse(mockSession);
        }),
        store,
      );
      await service.signIn(email: 'alex@example.com', password: '12345678');
      expect(store.enabled, isFalse);
      expect(store.deviceToken, isNull);
      expect(paths, ['/api/v1/auth/login']);
    },
  );

  testWidgets(
    'fingerprint setting loads even while email capability request is pending',
    (tester) async {
      final pending = Completer<ResponseBody>();
      final dio = mock((_) => pending.future);
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
            sessionStoreProvider.overrideWithValue(FingerprintStore()),
          ],
          child: const MaterialApp(
            home: Scaffold(body: AccountSecurityPanel()),
          ),
        ),
      );
      await tester.pump();
      await tester.pump();
      final toggle = tester.widget<SwitchListTile>(find.byType(SwitchListTile));
      expect(toggle.value, isTrue);
      pending.complete(MockHttpClientAdapter.jsonResponse({}));
      await tester.pumpAndSettle();
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  testWidgets(
    'delayed email status cannot restore an outdated fingerprint switch value',
    (tester) async {
      final service = DelayedSecurityService();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [authServiceProvider.overrideWithValue(service)],
          child: const MaterialApp(
            home: Scaffold(body: AccountSecurityPanel()),
          ),
        ),
      );
      await tester.pump();
      await tester.pump();
      expect(
        tester.widget<SwitchListTile>(find.byType(SwitchListTile)).value,
        isTrue,
      );
      await tester.tap(find.byType(Switch));
      await tester.pumpAndSettle();
      expect(service.enabled, isFalse);
      expect(
        tester.widget<SwitchListTile>(find.byType(SwitchListTile)).value,
        isFalse,
      );
      service.pending.complete({});
      await tester.pumpAndSettle();
      expect(
        tester.widget<SwitchListTile>(find.byType(SwitchListTile)).value,
        isFalse,
      );
      expect(tester.takeException(), isNull);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );

  test(
    'unsupported fingerprint can be cleared for password fallback',
    () async {
      final store = FingerprintStore()..supported = false;
      final service = AuthService(
        mock((_) async => MockHttpClientAdapter.jsonResponse(mockSession)),
        store,
      );
      expect(await service.fingerprintSupported(), isFalse);
      await expectLater(
        service.unlockFingerprint(),
        throwsA(isA<AuthFailure>()),
      );
      await service.clear();
      expect(
        (await service.signIn(
          email: 'alex@example.com',
          password: '12345678',
        )).id,
        1,
      );
      expect(store.enabled, isFalse);
    },
  );

  test(
    'verification transparently refreshes once; code errors and cooldown are readable',
    () async {
      final store = MemorySessionStore();
      var rotations = 0;
      var verify = 0;
      final service = AuthService(
        mock((options) async {
          if (options.path.endsWith('/login')) {
            return MockHttpClientAdapter.jsonResponse(mockSession);
          }
          if (options.path.endsWith('/refresh')) {
            rotations++;
            return MockHttpClientAdapter.jsonResponse(mockSession);
          }
          verify++;
          return MockHttpClientAdapter.jsonResponse(
            {},
            statusCode: verify == 1 ? 401 : 429,
            headers: {
              'retry-after': ['3600'],
            },
          );
        }),
        store,
      );
      await service.signIn(email: 'alex@example.com', password: '12345678');
      await expectLater(
        service.startCode(
          purpose: 'verification',
          email: 'alex@example.com',
          requestId: newEmailRequestId(),
        ),
        throwsA(
          isA<AuthFailure>().having(
            (e) => e.retryAfterSeconds,
            'cooldown',
            3600,
          ),
        ),
      );
      expect(rotations, 1);
      expect(verify, 2);
    },
  );

  test(
    'minimum build gate sends native build, stays locked offline and accepts rollback',
    () async {
      var enforced = true;
      var offline = false;
      final dio = mock((options) async {
        expect(options.headers['X-CraveWise-Platform'], 'android');
        expect(options.headers['X-CraveWise-Build'], 25);
        return MockHttpClientAdapter.jsonResponse({
          'minimum_android_build': 26,
          'enforced': enforced,
        }, statusCode: offline ? 503 : 200);
      });
      final controller = ClientPolicyController(dio, PolicyUpdates());
      addTearDown(controller.dispose);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(controller.state.required, isTrue);
      offline = true;
      await controller.check();
      expect(controller.state.required, isTrue);
      offline = false;
      enforced = false;
      await controller.check();
      expect(controller.state.required, isFalse);
    },
  );

  test(
    'unreachable initial metadata permits use; concurrent 426 survives a failed policy check',
    () async {
      final pending = Completer<ResponseBody>();
      var policyCalls = 0;
      final dio = mock((options) async {
        if (options.path.endsWith('/client-policy')) {
          policyCalls++;
          if (policyCalls == 1) {
            return MockHttpClientAdapter.jsonResponse({}, statusCode: 404);
          }
          return pending.future;
        }
        return MockHttpClientAdapter.jsonResponse({
          'minimum_android_build': 26,
        }, statusCode: 426);
      });
      final controller = ClientPolicyController(dio, PolicyUpdates());
      addTearDown(controller.dispose);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(controller.state.required, isFalse);
      final check = controller.check();
      await expectLater(
        dio.get<void>('/api/v1/auth/me'),
        throwsA(isA<DioException>()),
      );
      expect(controller.state.required, isTrue);
      pending.complete(MockHttpClientAdapter.jsonResponse({}, statusCode: 503));
      await check;
      expect(controller.state.required, isTrue);
    },
  );

  testWidgets(
    'recovery code screen sends once, explains cooldown and validates eight-character password',
    (tester) async {
      tester.view.physicalSize = const Size(320, 850);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      var sends = 0;
      var finishes = 0;
      final dio = mock((options) async {
        if (options.path.endsWith('/start')) {
          sends++;
          expect(
            (options.data as Map)['request_id'],
            matches(RegExp(r'^[a-f0-9-]{36}$')),
          );
          return MockHttpClientAdapter.jsonResponse({
            'challenge_id': 'test-challenge',
            'resend_after': 120,
            'expires_in': 600,
            'message': 'Check your email.',
          }, statusCode: 202);
        }
        finishes++;
        return MockHttpClientAdapter.jsonResponse({
          'detail': 'Code is invalid, expired or already used.',
        }, statusCode: 400);
      });
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
            sessionStoreProvider.overrideWithValue(MemorySessionStore()),
          ],
          child: const MaterialApp(
            home: EmailCodePage(purpose: 'recovery', email: 'alex@example.com'),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(sends, 1);
      expect(tester.takeException(), isNull);
      final resend = find.textContaining('Resend available');
      expect(resend, findsOneWidget);
      await tester.enterText(
        find.byKey(const ValueKey('email_code')),
        '12345678',
      );
      await tester.enterText(
        find.byKey(const ValueKey('reset_password')),
        'short',
      );
      final submit = find.widgetWithText(FilledButton, 'Reset password');
      await tester.ensureVisible(submit);
      await tester.tap(submit);
      await tester.pumpAndSettle();
      expect(find.text('Use 8–128 characters.'), findsOneWidget);
      expect(finishes, 0);
      await tester.pumpWidget(const SizedBox.shrink());
    },
  );
}
