import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  testWidgets(
    'full user flow: welcome, dashboard, pantry, needs, recommendations',
    (tester) async {
      tester.view.physicalSize = const Size(500, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        if (options.path == '/api/v1/ingredients') {
          return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
        }
        if (options.path == '/api/v1/recommendations') {
          return MockHttpClientAdapter.jsonResponse(
            mockRecommendationResponseJson,
          );
        }
        if (options.path == '/api/v1/auth/register') {
          return MockHttpClientAdapter.jsonResponse(
            mockSession,
            statusCode: 201,
          );
        }
        return MockHttpClientAdapter.jsonResponse({'status': 'ok'});
      });

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
            sessionStoreProvider.overrideWithValue(MemorySessionStore()),
          ],
          child: const CraveWiseApp(),
        ),
      );
      await tester.pumpAndSettle();

      // Welcome screen
      expect(find.text('Good food starts with what you have.'), findsOneWidget);
      await tester.ensureVisible(find.text('Get started'));
      await tester.tap(find.text('Get started'));
      await tester.pumpAndSettle();

      // Register before entering the authenticated app.
      await tester.enterText(find.byKey(const ValueKey('auth_name')), 'Alex');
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

      // Dashboard screen
      expect(find.text('A better plate, made simple.'), findsOneWidget);
      expect(find.text('NT\$100'), findsOneWidget);
      final pantryNav = find.byIcon(Icons.kitchen_outlined).last;
      await tester.ensureVisible(pantryNav);
      await tester.tap(pantryNav);
      await tester.pumpAndSettle();

      // Pantry screen
      expect(find.text('Start with your pantry.'), findsOneWidget);
      expect(find.text('Apple'), findsOneWidget);

      // Search and select spinach
      await tester.enterText(find.byType(TextField), 'spinach');
      await tester.pumpAndSettle();
      expect(find.text('Spinach'), findsOneWidget);

      await tester.ensureVisible(find.text('Spinach'));
      await tester.tap(find.text('Spinach'));
      await tester.pumpAndSettle();
      expect(find.text('1 selected'), findsOneWidget);

      // Navigate to Constraints
      await tester.ensureVisible(find.text('Set your needs'));
      await tester.tap(find.text('Set your needs'));
      await tester.pumpAndSettle();

      expect(find.text('Make it work for you.'), findsOneWidget);
      expect(find.text('Meal budget'), findsOneWidget);

      // Select Vegetarian restriction
      await tester.ensureVisible(find.text('Vegetarian'));
      await tester.tap(find.text('Vegetarian'));
      await tester.pumpAndSettle();
      expect(find.text('1 active'), findsOneWidget);

      // Navigate to Recommendations
      await tester.ensureVisible(find.text('Explore meal ideas'));
      await tester.tap(find.text('Explore meal ideas'));
      await tester.pump();
      await tester.pumpAndSettle();

      // Recommendations screen
      expect(find.text('Feasible meal ideas.'), findsOneWidget);
      expect(find.text('Rice egg congee'), findsOneWidget);
      expect(find.text('+NT\$1.44 est.'), findsOneWidget);
      expect(find.text('1 feasible'), findsOneWidget);
    },
  );
}
