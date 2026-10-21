import 'dart:convert';
import 'dart:io';

import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/modules/pantry/pages/pantry_page.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/pantry/widgets/ingredient_tile.dart';
import 'package:cravewise/modules/recommendations/widgets/pantry_adaptations.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

final _data =
    jsonDecode(
          File(
            'backend/app/data/ingredient_presentation.json',
          ).readAsStringSync(),
        )
        as Map<String, dynamic>;
final _entries = (_data['ingredients'] as Map<String, dynamic>).entries
    .toList();
final _catalog = [
  for (var index = 0; index < _entries.length; index++)
    PantryIngredient.fromJson({
      ..._entries[index].value as Map<String, dynamic>,
      'id': index + 1,
      'name': _entries[index].key,
    }),
];

void main() {
  test(
    '926 real identities retain English labels and native search discovery',
    () {
      expect(_catalog.length, 926);
      expect(_catalog.map((i) => i.category).toSet().length, 12);
      for (final query in ['감자', 'じゃがいも', '馬鈴薯']) {
        expect(
          _catalog.where((i) => i.matches(query)).map((i) => i.name),
          contains('potato'),
        );
      }
      expect(
        _catalog.where((i) => i.matches('scallion')).map((i) => i.name),
        contains('green onion'),
      );
      expect(
        _catalog.where((i) => i.matches('桂皮')).map((i) => i.name).toSet(),
        {'cassia bark', 'cinnamon stick'},
      );
      expect(
        _catalog.firstWhere((i) => i.name == 'ciba').displayName,
        'Pounded glutinous rice cake (ciba)',
      );
      expect(
        _catalog
            .where((i) => i.matches('Non-glutinous rice flour'))
            .map((i) => i.name),
        contains('joshinko rice flour'),
      );
    },
  );

  for (final width in [320.0, 390.0, 768.0]) {
    testWidgets('real catalog browsing and selection at $width px', (
      tester,
    ) async {
      tester.view.physicalSize = Size(width, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            pantryCatalogProvider.overrideWith((ref) async => _catalog),
          ],
          child: MaterialApp(theme: AppTheme.light, home: const PantryPage()),
        ),
      );
      await tester.pumpAndSettle();
      expect(tester.takeException(), isNull);
      expect(find.text('24 shown · 926 ingredients available'), findsOneWidget);
      await tester.ensureVisible(find.byKey(const ValueKey('pantry_view_all')));
      await tester.tap(find.byKey(const ValueKey('pantry_view_all')));
      await tester.pumpAndSettle();
      expect(
        find.text('926 shown · 926 ingredients available'),
        findsOneWidget,
      );
      expect(find.byType(IngredientTile).evaluate().length, lessThan(30));

      await tester.enterText(find.byType(TextField), '감자');
      await tester.pumpAndSettle();
      expect(find.text('1 result across all categories'), findsOneWidget);
      final potato = find.byKey(const ValueKey('ingredient_potato'));
      await tester.ensureVisible(potato);
      await tester.tap(
        find.descendant(of: potato, matching: find.text('Potato')),
      );
      await tester.pumpAndSettle();
      final container = ProviderScope.containerOf(
        tester.element(find.byType(PantryPage)),
      );
      expect(container.read(pantryProvider), {'potato'});
      expect(find.byKey(const ValueKey('chip_potato')), findsOneWidget);

      await tester.enterText(find.byType(TextField), '桂皮');
      await tester.pumpAndSettle();
      expect(
        find.byKey(const ValueKey('ingredient_cassia bark')),
        findsOneWidget,
      );
      expect(
        find.byKey(const ValueKey('ingredient_cinnamon stick')),
        findsOneWidget,
      );
      expect(container.read(pantryProvider), {'potato'});
      expect(tester.takeException(), isNull);
    });
  }

  testWidgets(
    'advisory alternative leaves the pantry unchanged and never invents an available herb',
    (tester) async {
      final controller = PantryController({'dried basil'});
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            pantryCatalogProvider.overrideWith((ref) async => _catalog),
            pantryProvider.overrideWith((ref) => controller),
          ],
          child: MaterialApp(
            theme: AppTheme.light,
            home: const Scaffold(
              body: SingleChildScrollView(
                child: PantryAdaptations(missingNames: {'basil', 'thyme'}),
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Possible alternative: Dried basil'), findsOneWidget);
      expect(find.text('Possible alternative: Dried thyme'), findsNothing);
      expect(controller.state, {'dried basil'});
    },
  );
}
