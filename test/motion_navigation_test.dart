import 'dart:async';
import 'dart:ui' as ui;

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/modules/auth/providers/auth_provider.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/shared/layouts/primary_shell.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:cravewise/shared/widgets/grain_background.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

Dio _dio() => Dio()
  ..transformer = SyncTransformer()
  ..httpClientAdapter = MockHttpClientAdapter((options) async {
    if (options.path.endsWith('/ingredients')) {
      return MockHttpClientAdapter.jsonResponse([
        ...mockIngredientsJson,
        for (var i = 0; i < 68; i++) {'id': 100 + i, 'name': 'ingredient $i'},
      ]);
    }
    if (options.path.endsWith('/preferences')) {
      return MockHttpClientAdapter.jsonResponse({
        'pantry': ['rice', 'egg'],
        'budget': 300,
        'restrictions': [],
      });
    }
    if (options.path.endsWith('/recommendations')) {
      return MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson);
    }
    return MockHttpClientAdapter.jsonResponse(mockSession);
  });

Future<ProviderContainer> _mount(
  WidgetTester tester, {
  double width = 390,
  bool reduced = false,
  String route = AppRoutes.dashboard,
}) async {
  tester.view.physicalSize = Size(width, 844);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.resetPhysicalSize);
  addTearDown(tester.view.resetDevicePixelRatio);
  final container = ProviderContainer(
    overrides: [
      dioProvider.overrideWithValue(_dio()),
      sessionStoreProvider.overrideWithValue(MemorySessionStore('saved')),
    ],
  );
  addTearDown(container.dispose);
  await tester.pumpWidget(
    UncontrolledProviderScope(
      container: container,
      child: MaterialApp(
        theme: AppTheme.light,
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(disableAnimations: reduced),
          child: child!,
        ),
        home: PrimaryShell(initialRoute: route),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return container;
}

Future<void> _tab(WidgetTester tester, int index) async {
  tester
      .widget<NavigationBar>(find.byType(NavigationBar))
      .onDestinationSelected!(index);
  await tester.pump();
}

double _translation(WidgetTester tester, String route) => tester
    .widget<FractionalTranslation>(
      find.byKey(ValueKey('primary_transition_$route')),
    )
    .translation
    .dx;

void main() {
  setUp(() {
    // Motion tests model an installed Android client; native build identity is
    // independent of animation. Missing/hung metadata is covered separately.
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('com.cravewise.cravewise/updates'),
          (call) async => call.method == 'installedApp'
              ? {'version': '0.7.6', 'versionCode': 25}
              : null,
        );
  });
  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
          const MethodChannel('com.cravewise.cravewise/updates'),
          null,
        );
  });
  testWidgets(
    'restriction popup retains Your Needs before, during and after use',
    (tester) async {
      final container = await _mount(tester, route: AppRoutes.constraints);
      int selected() => tester
          .widget<NavigationBar>(find.byType(NavigationBar))
          .selectedIndex;
      final dropdown = find.byType(DropdownButtonFormField<String>);
      expect(selected(), 2);
      await tester.ensureVisible(dropdown);
      await tester.tap(dropdown);
      await tester.pumpAndSettle();
      expect(selected(), 2);
      await tester.tapAt(const Offset(5, 5));
      await tester.pumpAndSettle();
      expect(selected(), 2);
      await tester.tap(dropdown);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Egg-free').last);
      await tester.pumpAndSettle();
      expect(container.read(constraintsProvider).restrictions, contains('egg'));
      expect(selected(), 2);

      // Even a named transient route cannot impersonate a primary page.
      final context = tester.element(
        find.byType(DropdownButtonFormField<String>),
      );
      unawaited(
        showDialog<void>(
          context: context,
          useRootNavigator: false,
          routeSettings: const RouteSettings(name: AppRoutes.dashboard),
          builder: (_) => const AlertDialog(content: Text('Transient dialog')),
        ),
      );
      await tester.pumpAndSettle();
      expect(selected(), 2);
      Navigator.of(context).pop();
      await tester.pumpAndSettle();
      expect(selected(), 2);
    },
  );

  for (final register in [false, true]) {
    testWidgets(
      '${register ? 'signup' : 'login'} enters the farm without waiting for motion',
      (tester) async {
        final container = ProviderContainer(
          overrides: [
            dioProvider.overrideWithValue(_dio()),
            sessionStoreProvider.overrideWithValue(MemorySessionStore()),
          ],
        );
        addTearDown(container.dispose);
        await tester.pumpWidget(
          UncontrolledProviderScope(
            container: container,
            child: const CraveWiseApp(),
          ),
        );
        await tester.pumpAndSettle();
        Navigator.of(
          tester.element(find.text('Get started')),
        ).pushNamed(register ? AppRoutes.signup : AppRoutes.login);
        await tester.pumpAndSettle();
        if (register) {
          await tester.enterText(
            find.byKey(const ValueKey('auth_name')),
            'Alex',
          );
        }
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
        for (
          var i = 0;
          i < 12 && find.byType(PrimaryShell).evaluate().isEmpty;
          i++
        ) {
          await tester.pump(const Duration(milliseconds: 10));
        }
        expect(container.read(authProvider).customer, isNotNull);
        expect(find.text('My pantry'), findsOneWidget);
        final background = find.descendant(
          of: find.byType(PrimaryShell),
          matching: find.byType(GrainBackground),
        );
        expect(
          tester.widget<GrainBackground>(background).entrance,
          lessThan(1),
        );
        await _tab(tester, 1);
        await tester.pumpAndSettle();
        expect(find.text('Your ingredients'), findsOneWidget);
        expect(tester.binding.hasScheduledFrame, isFalse);
        expect(tester.takeException(), isNull);
      },
    );
  }

  testWidgets('keyboard view focus is safe while auth views overlap', (
    tester,
  ) async {
    final container = ProviderContainer(
      overrides: [
        dioProvider.overrideWithValue(_dio()),
        sessionStoreProvider.overrideWithValue(MemorySessionStore()),
      ],
    );
    addTearDown(container.dispose);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: const CraveWiseApp(),
      ),
    );
    await tester.pumpAndSettle();
    final signingIn = container
        .read(authProvider.notifier)
        .signIn(email: 'preview@example.com', password: 'test passphrase only');
    for (var i = 0; i < 8 && find.text('My pantry').evaluate().isEmpty; i++) {
      await tester.pump(const Duration(milliseconds: 10));
    }
    await signingIn;
    expect(find.byType(MaterialApp), findsAtLeastNWidgets(2));
    for (final direction in [
      ui.ViewFocusDirection.forward,
      ui.ViewFocusDirection.backward,
    ]) {
      tester.binding.handleViewFocusChanged(
        ui.ViewFocusEvent(
          viewId: tester.view.viewId,
          state: ui.ViewFocusState.focused,
          direction: direction,
        ),
      );
      await tester.pump();
      expect(tester.takeException(), isNull);
    }
    await tester.pumpAndSettle();
    expect(find.text('My pantry'), findsOneWidget);
  });

  for (final width in [320.0, 360.0, 390.0, 430.0]) {
    testWidgets('direction, stable bar and responsive controls at $width', (
      tester,
    ) async {
      await _mount(tester, width: width);
      final bar = tester.getRect(find.byType(NavigationBar));
      void expectBlendedNavigation() {
        final navigation = tester.widget<NavigationBar>(
          find.byType(NavigationBar),
        );
        expect(navigation.backgroundColor, Colors.transparent);
        expect(navigation.surfaceTintColor, Colors.transparent);
        expect(navigation.elevation, 0);
        final ground = tester.widget<DecoratedBox>(
          find.byKey(const ValueKey('farm_navigation_ground')),
        );
        final decoration = ground.decoration as BoxDecoration;
        expect(decoration.color, isNull);
        expect(decoration.borderRadius, isNull);
        expect(decoration.boxShadow, isNull);
        expect(
          find.ancestor(
            of: find.byType(NavigationBar),
            matching: find.byType(GrainBackground),
          ),
          findsOneWidget,
        );
      }

      expectBlendedNavigation();
      await _tab(tester, 1);
      await tester.pump(const Duration(milliseconds: 45));
      expect(_translation(tester, AppRoutes.pantry), greaterThan(0));
      expect(tester.getRect(find.byType(NavigationBar)), bar);
      expect(
        tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
        1,
      );
      await tester.pumpAndSettle();
      expect(find.text('Your ingredients'), findsOneWidget);
      expectBlendedNavigation();
      await tester.enterText(find.byType(TextField), 'rice');
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byKey(const ValueKey('ingredient_rice')));
      await tester.tap(find.byKey(const ValueKey('ingredient_rice')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('chip_rice')), findsNothing);
      await _tab(tester, 0);
      await tester.pump(const Duration(milliseconds: 45));
      expect(_translation(tester, AppRoutes.dashboard), lessThan(0));
      await tester.pumpAndSettle();
      expect(find.text('My pantry'), findsOneWidget);
      expectBlendedNavigation();
      await _tab(tester, 2);
      await tester.pumpAndSettle();
      expect(find.text('Set your preferences'), findsOneWidget);
      expectBlendedNavigation();
      // A nonadjacent destination still uses the ordered forward direction.
      await _tab(tester, 3);
      await tester.pump(const Duration(milliseconds: 45));
      expect(_translation(tester, AppRoutes.recommendations), greaterThan(0));
      await tester.pumpAndSettle();
      expect(find.text('Meals for you'), findsOneWidget);
      expectBlendedNavigation();
      expect(tester.takeException(), isNull);
      expect(tester.binding.hasScheduledFrame, isFalse);
    });
  }

  testWidgets(
    'deliberate swipes sync tabs; short, diagonal and edge drags do not',
    (tester) async {
      await _mount(tester);
      Future<void> drag(Offset offset) async {
        await tester.drag(find.text('WELCOME HOME,'), offset);
        await tester.pumpAndSettle();
      }

      await drag(const Offset(-38, 0));
      expect(find.text('My pantry'), findsOneWidget);
      await drag(const Offset(-100, 60));
      expect(find.text('My pantry'), findsOneWidget);
      await drag(const Offset(110, 0));
      expect(find.text('My pantry'), findsOneWidget);
      await drag(const Offset(-120, 0));
      expect(find.text('Your ingredients'), findsOneWidget);
      expect(
        tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
        1,
      );
      await tester.drag(find.text('Your ingredients'), const Offset(120, 0));
      await tester.pumpAndSettle();
      expect(find.text('My pantry'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets('vertical catalog scroll and slider retain gesture ownership', (
    tester,
  ) async {
    final container = await _mount(tester, route: AppRoutes.pantry);
    final all = find.byKey(const ValueKey('pantry_view_all'));
    await tester.ensureVisible(all);
    await tester.tap(all);
    await tester.pumpAndSettle();
    await tester.ensureVisible(
      find.byKey(const ValueKey('pantry_ingredient_list')),
    );
    await tester.drag(
      find.byKey(const ValueKey('pantry_ingredient_list')),
      const Offset(-12, -230),
    );
    await tester.pumpAndSettle();
    expect(find.text('Your ingredients'), findsOneWidget);
    final scroll = tester.widget<ListView>(
      find.byKey(const ValueKey('pantry_ingredient_list')),
    );
    expect(scroll.controller!.offset, greaterThan(0));
    await _tab(tester, 2);
    await tester.pumpAndSettle();
    final before = container.read(constraintsProvider).budget;
    final slider = find.byType(Slider);
    final sliderRect = tester.getRect(slider);
    final start = tester.getTopLeft(slider) + const Offset(100, 24);
    await tester.dragFrom(start, const Offset(100, 0));
    await tester.pumpAndSettle();
    expect(container.read(constraintsProvider).budget, isNot(before));
    expect(tester.getRect(slider), sliderRect);
    await tester.pump(const Duration(milliseconds: 800));
    await tester.pumpAndSettle();
    expect(find.text('Set your preferences'), findsOneWidget);
    expect(
      tester.widget<NavigationBar>(find.byType(NavigationBar)).selectedIndex,
      2,
    );
    expect(tester.takeException(), isNull);
  });

  testWidgets('reduced motion has no entry, parallax or lateral travel', (
    tester,
  ) async {
    await _mount(tester, reduced: true);
    expect(
      tester.widget<GrainBackground>(find.byType(GrainBackground)).entrance,
      1,
    );
    await _tab(tester, 3);
    await tester.pump();
    expect(find.text('Meals for you'), findsOneWidget);
    final background = tester.widget<GrainBackground>(
      find.byType(GrainBackground),
    );
    expect(background.scene, 0);
    expect(background.entrance, 1);
    expect(
      find.byKey(const ValueKey('primary_transition_/recommendations')),
      findsNothing,
    );
    await tester.pumpAndSettle();
    expect(tester.binding.hasScheduledFrame, isFalse);
    expect(tester.takeException(), isNull);
  });

  testWidgets('enabling reduced motion during entry settles without replay', (
    tester,
  ) async {
    final reduced = ValueNotifier(false);
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          dioProvider.overrideWithValue(_dio()),
          sessionStoreProvider.overrideWithValue(MemorySessionStore('saved')),
        ],
        child: MaterialApp(
          theme: AppTheme.light,
          builder: (context, child) => ValueListenableBuilder<bool>(
            valueListenable: reduced,
            child: child,
            builder: (context, value, child) => MediaQuery(
              data: MediaQuery.of(context).copyWith(disableAnimations: value),
              child: child!,
            ),
          ),
          home: const PrimaryShell(initialRoute: AppRoutes.dashboard),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 120));
    expect(
      tester.widget<GrainBackground>(find.byType(GrainBackground)).entrance,
      lessThan(1),
    );
    reduced.value = true;
    await tester.pumpAndSettle();
    expect(
      tester.widget<GrainBackground>(find.byType(GrainBackground)).entrance,
      1,
    );
    expect(tester.binding.hasScheduledFrame, isFalse);
    reduced.value = false;
    await tester.pumpAndSettle();
    expect(
      tester.widget<GrainBackground>(find.byType(GrainBackground)).entrance,
      1,
    );
    expect(tester.binding.hasScheduledFrame, isFalse);
    await tester.pumpWidget(const SizedBox.shrink());
    reduced.dispose();
    expect(tester.takeException(), isNull);
  });

  testWidgets(
    'restored session enters Home despite preference failure; controls work during entry',
    (tester) async {
      final refresh = Completer<ResponseBody>();
      final dio = Dio()
        ..httpClientAdapter = MockHttpClientAdapter((options) async {
          if (options.path.endsWith('/refresh')) return refresh.future;
          return MockHttpClientAdapter.jsonResponse({}, statusCode: 503);
        });
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
            sessionStoreProvider.overrideWithValue(MemorySessionStore('saved')),
          ],
          child: const CraveWiseApp(),
        ),
      );
      await tester.pump();
      expect(find.textContaining('Restoring your session'), findsOneWidget);
      refresh.complete(MockHttpClientAdapter.jsonResponse(mockSession));
      for (var i = 0; i < 8 && find.text('My pantry').evaluate().isEmpty; i++) {
        await tester.pump(const Duration(milliseconds: 10));
      }
      expect(find.text('My pantry'), findsOneWidget);
      final world = find.descendant(
        of: find.byType(PrimaryShell),
        matching: find.byType(GrainBackground),
      );
      expect(tester.widget<GrainBackground>(world).entrance, lessThan(1));
      await _tab(tester, 2);
      await tester.pumpAndSettle();
      expect(find.text('Set your preferences'), findsOneWidget);
      expect(find.text('Reload saved setup'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );

  testWidgets(
    'Settings returns through active tab and cooking sheet leaves navigation usable',
    (tester) async {
      await _mount(tester);
      await tester.tap(find.byTooltip('Settings'));
      await tester.pumpAndSettle();
      await _tab(tester, 0);
      await tester.pumpAndSettle();
      expect(find.text('My pantry'), findsOneWidget);
      await _tab(tester, 3);
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.text('Cooking Instructions'));
      await tester.tap(find.text('Cooking Instructions'));
      await tester.pumpAndSettle();
      await tester.tap(find.byTooltip('Close cooking instructions'));
      await tester.pumpAndSettle();
      await _tab(tester, 1);
      await tester.pumpAndSettle();
      expect(find.text('Your ingredients'), findsOneWidget);
      expect(tester.takeException(), isNull);
    },
  );
}
