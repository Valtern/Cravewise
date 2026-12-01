import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/modules/pantry/widgets/ingredient_tile.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final textScale in [1.0, 2.0]) {
    testWidgets('ingredient rows remain usable at text scale $textScale', (
      tester,
    ) async {
      var toggles = 0;
      await tester.pumpWidget(
        MaterialApp(
          home: MediaQuery(
            data: MediaQueryData(textScaler: TextScaler.linear(textScale)),
            child: Scaffold(
              body: Column(
                children: [
                  IngredientTile(
                    ingredient: const PantryIngredient(id: 1, name: 'rice'),
                    selected: false,
                    onTap: () => toggles++,
                  ),
                  IngredientTile(
                    ingredient: const PantryIngredient(
                      id: 2,
                      name: 'black pepper',
                      aliases: ['peppercorn'],
                    ),
                    selected: false,
                    onTap: () => toggles++,
                  ),
                ],
              ),
            ),
          ),
        ),
      );

      final plainRow = find.byType(IngredientTile).first;
      expect(tester.getSize(plainRow).height, greaterThanOrEqualTo(48));
      await tester.tap(plainRow);
      await tester.pumpAndSettle();
      expect(toggles, 1);

      await tester.tap(find.byTooltip('About Black pepper'));
      await tester.pumpAndSettle();
      expect(find.text('Search names: peppercorn'), findsOneWidget);
      expect(toggles, 1);
      await tester.tap(find.text('Close'));
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
    });
  }
}
