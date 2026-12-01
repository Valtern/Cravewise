import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final textScale in [1.0, 2.0]) {
    testWidgets('search preserves browse state at text scale $textScale', (
      tester,
    ) async {
      tester.view.physicalSize = const Size(320, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      const catalog = [
        PantryIngredient(id: 1, name: 'rice', category: 'Grains'),
        PantryIngredient(id: 2, name: 'spinach', category: 'Vegetables'),
      ];
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            pantryCatalogProvider.overrideWith((ref) async => catalog),
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            builder: (context, child) => MediaQuery(
              data: MediaQuery.of(context).copyWith(
                textScaler: TextScaler.linear(textScale),
                disableAnimations: true,
              ),
              child: child!,
            ),
            home: const PantryPage(),
          ),
        ),
      );
      await tester.pumpAndSettle();
      await tester.ensureVisible(find.byType(DropdownButtonFormField<String>));
      await tester.tap(find.byType(DropdownButtonFormField<String>));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Grains').last);
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'spinach');
      await tester.pumpAndSettle();
      expect(find.byType(DropdownButtonFormField<String>), findsNothing);
      expect(find.byKey(const ValueKey('pantry_view_all')), findsNothing);
      expect(find.text('1 result across all categories'), findsOneWidget);
      final list = find.byKey(const ValueKey('pantry_ingredient_list'));
      expect(tester.getSize(list).height, lessThan(120));
      await tester.ensureVisible(
        find.byKey(const ValueKey('ingredient_spinach')),
      );
      await tester.tap(find.byKey(const ValueKey('ingredient_spinach')));
      await tester.pumpAndSettle();
      expect(
        ProviderScope.containerOf(
          tester.element(find.byType(PantryPage)),
        ).read(pantryProvider),
        {'spinach'},
      );
      await tester.ensureVisible(find.byTooltip('Clear ingredient search'));
      await tester.tap(find.byTooltip('Clear ingredient search'));
      await tester.pumpAndSettle();
      expect(find.text('Grains'), findsOneWidget);
      expect(find.byKey(const ValueKey('ingredient_rice')), findsOneWidget);
      expect(find.byKey(const ValueKey('ingredient_spinach')), findsNothing);
      expect(tester.takeException(), isNull);
    });
  }
}
