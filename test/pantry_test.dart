import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/pantry/services/pantry_service.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  group('PantryIngredient model', () {
    test('deserializes JSON correctly and formats displayName', () {
      final item = PantryIngredient.fromJson(const {'id': 34, 'name': 'green onion'});
      expect(item.id, 34);
      expect(item.name, 'green onion');
      expect(item.displayName, 'Green onion');
    });

    test('displayName handles single word and empty edge cases', () {
      expect(const PantryIngredient(id: 1, name: 'apple').displayName, 'Apple');
      expect(const PantryIngredient(id: 2, name: '').displayName, '');
    });
  });

  group('PantryService', () {
    test('fetches and maps canonical ingredients via Dio', () async {
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        expect(options.path, '/api/v1/ingredients');
        return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
      });

      final service = PantryService(dio);
      final ingredients = await service.getIngredients();

      expect(ingredients.length, 6);
      expect(ingredients.first.name, 'apple');
      expect(ingredients.first.displayName, 'Apple');
      expect(ingredients.any((i) => i.name == 'spinach'), isTrue);
    });
  });

  group('PantryController', () {
    test('toggles, removes, and preserves canonical names in set', () {
      final controller = PantryController();
      expect(controller.state, isEmpty);

      controller.toggle('spinach');
      expect(controller.state, {'spinach'});

      controller.toggle('rice');
      expect(controller.state, {'spinach', 'rice'});

      // Toggling an existing ingredient removes it
      controller.toggle('spinach');
      expect(controller.state, {'rice'});

      controller.remove('rice');
      expect(controller.state, isEmpty);
    });
  });

  group('PantryPage widget', () {
    testWidgets('loads canonical ingredients, allows searching and selecting', (tester) async {
      tester.view.physicalSize = const Size(500, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
      });

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            initialRoute: AppRoutes.pantry,
            onGenerateRoute: AppRoutes.onGenerateRoute,
          ),
        ),
      );

      // Initially shows loading state then settles with catalog
      await tester.pump();
      await tester.pumpAndSettle();

      expect(find.text('Start with your pantry.'), findsOneWidget);
      expect(find.text('0 selected'), findsOneWidget);
      expect(find.text('Apple'), findsOneWidget);
      expect(find.text('Spinach'), findsOneWidget);

      // Search for 'spinach'
      await tester.enterText(find.byType(TextField), 'spinach');
      await tester.pumpAndSettle();

      expect(find.text('Spinach'), findsOneWidget);
      expect(find.text('Apple'), findsNothing);

      // Ensure visible and tap Spinach to add to shelf
      await tester.ensureVisible(find.text('Spinach'));
      await tester.tap(find.text('Spinach'));
      await tester.pumpAndSettle();

      expect(find.text('1 selected'), findsOneWidget);
      expect(find.byKey(const ValueKey('chip_spinach')), findsOneWidget);

      // Tap on chip delete to remove
      final deleteIcon = find.descendant(
        of: find.byKey(const ValueKey('chip_spinach')),
        matching: find.byIcon(Icons.close),
      );
      await tester.ensureVisible(deleteIcon);
      await tester.tap(deleteIcon);
      await tester.pumpAndSettle();

      expect(find.text('0 selected'), findsOneWidget);
    });

    testWidgets('shows error state and handles retry', (tester) async {
      tester.view.physicalSize = const Size(500, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      var callCount = 0;
      final dio = Dio();
      dio.httpClientAdapter = MockHttpClientAdapter((options) async {
        callCount++;
        if (callCount == 1) {
          return MockHttpClientAdapter.jsonResponse(
            {'detail': 'Service unavailable'},
            statusCode: 503,
          );
        }
        return MockHttpClientAdapter.jsonResponse(mockIngredientsJson);
      });

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            dioProvider.overrideWithValue(dio),
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            home: const PantryPage(),
          ),
        ),
      );

      await tester.pump();
      await tester.pumpAndSettle();
      expect(find.text('Could not load ingredients.'), findsOneWidget);
      expect(find.text('Retry loading catalog'), findsOneWidget);

      // Tap retry
      await tester.ensureVisible(find.text('Retry loading catalog'));
      await tester.tap(find.text('Retry loading catalog'));
      await tester.pump();
      await tester.pumpAndSettle();

      expect(find.text('Could not load ingredients.'), findsNothing);
      expect(find.text('Apple'), findsOneWidget);
      expect(callCount, 2);
    });
  });
}
