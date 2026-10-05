import 'dart:convert';
import 'dart:io';

import 'package:cravewise/modules/updates/models/app_release.dart';
import 'package:cravewise/modules/updates/providers/update_provider.dart';
import 'package:cravewise/modules/updates/services/apk_download_io.dart';
import 'package:cravewise/modules/updates/services/update_service.dart';
import 'package:cravewise/modules/updates/widgets/settings_icon.dart';
import 'package:cravewise/modules/updates/widgets/update_panel.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

Map<String, dynamic> releaseData({int code = 3}) => {
  'version': '0.2.1',
  'versionCode': code,
  'apkUrl':
      'https://github.com/Valtern/Cravewise-Releases/releases/download/v0.2.1/cravewise-v0.2.1.apk',
  'sha256': 'a' * 64,
  'releaseNotes': ['Session recovery improvements'],
};

class FakeUpdates extends UpdateService {
  bool enabled = true;
  bool failCheck = false;
  bool failDownload = false;
  bool canInstall = true;
  int code = 3;
  int checks = 0;
  int downloads = 0;
  int installs = 0;
  @override
  bool get supported => enabled;
  @override
  Future<InstalledApp> installedApp() async =>
      const InstalledApp(version: '0.2.0', versionCode: 2);
  @override
  Future<AppRelease> check() async {
    checks++;
    if (failCheck) throw const FormatException('offline');
    return AppRelease.fromJson(releaseData(code: code));
  }

  @override
  Future<String> download(
    AppRelease release,
    void Function(int, int) progress,
    CancelToken token,
  ) async {
    downloads++;
    progress(50, 100);
    if (failDownload) throw const FormatException('checksum');
    progress(100, 100);
    return '/cache/updates/update.apk';
  }

  @override
  Future<bool> install(String path, AppRelease release) async {
    installs++;
    return canInstall;
  }
}

Future<void> checked(UpdateController controller) async {
  await Future<void>.delayed(Duration.zero);
  expect(controller.state.phase, isNot(UpdatePhase.checking));
}

void main() {
  test('compatible CD traceability fields preserve installed updater parsing', () {
    final data = releaseData()
      ..['sourceCommit'] = 'b' * 40
      ..['sourcePr'] = 17;
    final release = AppRelease.fromJson(data);
    expect(release.versionCode, 3);
    expect(release.releaseNotes, ['Session recovery improvements']);
  });
  test('decodes GitHub raw manifest served as text/plain', () async {
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        expect(options.headers['Authorization'], isNull);
        return ResponseBody.fromString(
          jsonEncode(releaseData()),
          200,
          headers: {
            Headers.contentTypeHeader: ['text/plain; charset=utf-8'],
          },
        );
      });
    final release = await UpdateService(dio: dio).check();
    expect(release.versionCode, 3);
  });
  test('rejects a manifest whose JSON root is not an object', () async {
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter(
        (_) async => ResponseBody.fromString('[]', 200),
      );
    await expectLater(UpdateService(dio: dio).check(), throwsFormatException);
  });
  test(
    'public manifest request has no account credentials and fails safely offline',
    () async {
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          expect(options.uri.host, 'raw.githubusercontent.com');
          expect(options.headers['Authorization'], isNull);
          throw DioException(
            requestOptions: options,
            type: DioExceptionType.connectionError,
          );
        });
      await expectLater(
        UpdateService(dio: dio).check(),
        throwsA(isA<DioException>()),
      );
    },
  );
  testWidgets(
    'preferences and updater outages cannot block authenticated Home',
    (tester) async {
      final updates = FakeUpdates()..failCheck = true;
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if (options.path.endsWith('/preferences')) {
            return MockHttpClientAdapter.jsonResponse({}, statusCode: 404);
          }
          return MockHttpClientAdapter.jsonResponse(mockSession);
        });
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            updateServiceProvider.overrideWithValue(updates),
            dioProvider.overrideWithValue(dio),
            sessionStoreProvider.overrideWithValue(
              MemorySessionStore('stored'),
            ),
          ],
          child: const CraveWiseApp(),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Alex'), findsOneWidget);
      expect(find.text('My pantry'), findsOneWidget);
      expect(find.textContaining('current service version'), findsOneWidget);
      expect(find.text('Retry session'), findsNothing);
    },
  );
  test('valid metadata uses a numeric Android build code', () {
    final release = AppRelease.fromJson(releaseData(code: 10));
    expect(release.versionCode, 10);
    expect(release.sha256, 'a' * 64);
  });
  for (final invalid in [
    {'versionCode': '3'},
    {'versionCode': 0},
    {'versionCode': 1.2},
    {'sha256': 'not-a-hash'},
    {'version': ''},
    {'apkUrl': 'http://github.com/Valtern/Cravewise-Releases/file.apk'},
    {'apkUrl': 'https://evil.example/file.apk'},
    {
      'apkUrl':
          'https://github.com/Valtern/AnotherRepo/releases/download/v0.2.1/a.apk',
    },
    {'releaseNotes': null},
  ]) {
    test('rejects malformed manifest $invalid', () {
      expect(
        () => AppRelease.fromJson({...releaseData(), ...invalid}),
        throwsFormatException,
      );
    });
  }
  test(
    'rejects missing manifest fields',
    () => expect(() => AppRelease.fromJson({}), throwsFormatException),
  );

  for (final code in [1, 2, 10]) {
    test('startup compares installed 2 with remote $code once', () async {
      final service = FakeUpdates()..code = code;
      final controller = UpdateController(service);
      addTearDown(controller.dispose);
      await checked(controller);
      expect(controller.state.available, code > 2);
      expect(service.checks, 1);
    });
  }
  test(
    'startup check failure is quiet; manual failure is visible and retryable',
    () async {
      final service = FakeUpdates()..failCheck = true;
      final controller = UpdateController(service);
      addTearDown(controller.dispose);
      await checked(controller);
      expect(controller.state.message, isNull);
      expect(controller.state.installed?.versionCode, 2);
      await controller.check(manual: true);
      expect(controller.state.phase, UpdatePhase.error);
      service.failCheck = false;
      await controller.check(manual: true);
      expect(controller.state.available, isTrue);
    },
  );
  test(
    'download is user initiated, reports progress, and retries install permission',
    () async {
      final service = FakeUpdates()..canInstall = false;
      final controller = UpdateController(service);
      addTearDown(controller.dispose);
      final seen = <double?>[];
      controller.addListener((s) => seen.add(s.progress));
      await checked(controller);
      expect(service.downloads, 0);
      await controller.downloadAndInstall();
      expect(seen, contains(0.5));
      expect(controller.state.phase, UpdatePhase.ready);
      expect(
        controller.state.message,
        contains('Allow installs from CraveWise'),
      );
      service.canInstall = true;
      await controller.downloadAndInstall();
      expect(service.downloads, 1);
      expect(service.installs, 2);
    },
  );
  test('failed checksum/download never opens installer', () async {
    final service = FakeUpdates()..failDownload = true;
    final controller = UpdateController(service);
    addTearDown(controller.dispose);
    await checked(controller);
    await controller.downloadAndInstall();
    expect(service.installs, 0);
    expect(controller.state.phase, UpdatePhase.error);
  });
  for (final valid in [true, false]) {
    test(
      'streamed APK checksum ${valid ? 'match keeps file' : 'mismatch deletes file'}',
      () async {
        final directory = await Directory.systemTemp.createTemp(
          'cravewise-apk-test-',
        );
        addTearDown(() => directory.delete(recursive: true));
        final bytes = [80, 75, 3, 4, ...List.filled(1024, 7)];
        final release = AppRelease.fromJson({
          ...releaseData(),
          'sha256': valid ? sha256.convert(bytes).toString() : 'a' * 64,
        });
        final dio = Dio()
          ..httpClientAdapter = MockHttpClientAdapter(
            (options) async => ResponseBody.fromBytes(
              bytes,
              200,
              headers: {
                'content-length': ['${bytes.length}'],
              },
            ),
          );
        final path = '${directory.path}/update.apk';
        final operation = downloadVerifiedApk(
          dio,
          release,
          path,
          (_, _) {},
          CancelToken(),
        );
        if (valid) {
          await operation;
          expect(await File(path).readAsBytes(), bytes);
        } else {
          await expectLater(operation, throwsFormatException);
          expect(await File(path).exists(), isFalse);
        }
      },
    );
  }
  test('rejects APK redirects outside GitHub HTTPS asset hosts', () async {
    final directory = await Directory.systemTemp.createTemp(
      'cravewise-apk-test-',
    );
    addTearDown(() => directory.delete(recursive: true));
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter(
        (options) async => ResponseBody.fromBytes(
          [],
          302,
          headers: {
            'location': ['http://evil.example/a.apk'],
          },
        ),
      );
    await expectLater(
      downloadVerifiedApk(
        dio,
        AppRelease.fromJson(releaseData()),
        '${directory.path}/update.apk',
        (_, _) {},
        CancelToken(),
      ),
      throwsFormatException,
    );
  });
  testWidgets(
    'Settings badge and update panel reflect availability at narrow width',
    (tester) async {
      tester.view.physicalSize = const Size(320, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      final service = FakeUpdates();
      await tester.pumpWidget(
        ProviderScope(
          overrides: [updateServiceProvider.overrideWithValue(service)],
          child: const MaterialApp(
            home: Scaffold(
              body: SingleChildScrollView(
                child: Column(children: [SettingsIcon(), UpdatePanel()]),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(
        find.byKey(const ValueKey('settings_update_badge')),
        findsOneWidget,
      );
      expect(find.text('Update available · Version 0.2.1'), findsOneWidget);
      expect(find.text('Download and install update'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
  testWidgets(
    'current version has no badge and unsupported platforms hide installer',
    (tester) async {
      final service = FakeUpdates()..code = 2;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [updateServiceProvider.overrideWithValue(service)],
          child: const MaterialApp(
            home: Scaffold(
              body: Column(children: [SettingsIcon(), UpdatePanel()]),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('settings_update_badge')), findsNothing);
      expect(find.text('Download and install update'), findsNothing);
      service.enabled = false;
      await tester.pumpWidget(
        ProviderScope(
          overrides: [updateServiceProvider.overrideWithValue(service)],
          child: const MaterialApp(home: Scaffold(body: UpdatePanel())),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('App updates'), findsNothing);
    },
  );
}
