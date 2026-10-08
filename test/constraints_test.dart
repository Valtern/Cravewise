import 'package:cravewise/modules/constraints/models/meal_constraints.dart';
import 'package:cravewise/modules/constraints/pages/constraints_page.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('MealConstraints model & controller', () {
    test('default budget is 100 TWD and restrictions are empty', () {
      final constraints = const MealConstraints();
      expect(constraints.budget, 100);
      expect(constraints.restrictions, isEmpty);
    });

    test('supports 0 TWD budget for pantry-only mode', () {
      final controller = ConstraintsController();
      controller.setBudget(0);
      expect(controller.state.budget, 0);
    });

    test(
      'No limit survives restriction edits and returns to a numeric limit',
      () {
        final controller = ConstraintsController();
        controller.setNoLimit();
        controller.toggleRestriction('egg');
        expect(controller.state.budget, isNull);
        expect(controller.state.restrictions, {'egg'});
        controller.setBudget(300);
        expect(controller.state.budget, 300);
      },
    );

    test('toggles canonical restrictions and formats friendly labels', () {
      final controller = ConstraintsController();
      controller.toggleRestriction('vegetarian');
      controller.toggleRestriction('pork');

      expect(controller.state.restrictions, contains('vegetarian'));
      expect(controller.state.restrictions, contains('pork'));
      expect(formatRestrictionLabel('pork'), 'No pork');
      expect(formatRestrictionLabel('dairy'), 'Dairy-free');
      expect(formatRestrictionLabel('vegetarian'), 'Vegetarian');

      controller.toggleRestriction('pork');
      expect(controller.state.restrictions.contains('pork'), isFalse);
    });
  });

  group('ConstraintsPage widget', () {
    testWidgets(
      'renders TWD budget, quick presets, and canonical restriction chips',
      (tester) async {
        tester.view.physicalSize = const Size(500, 1000);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.light,
            home: const ProviderScope(child: ConstraintsPage()),
          ),
        );

        expect(find.text('Meal budget'), findsOneWidget);
        expect(find.text('NT\$100'), findsWidgets);
        expect(find.byType(DropdownButtonFormField<String>), findsOneWidget);

        await tester.tap(find.text('No limit'));
        await tester.pumpAndSettle();
        expect(find.text('Spending does not filter recipes'), findsOneWidget);

        // Tap preset NT$0 (Pantry only)
        await tester.tap(find.text('NT\$0'));
        await tester.pumpAndSettle();

        expect(find.byKey(const ValueKey<int?>(0)), findsOneWidget);
        expect(
          find.text('pantry only (zero additional spend)'),
          findsOneWidget,
        );

        // Tap 'Vegetarian' restriction chip
        await tester.tap(find.byType(DropdownButtonFormField<String>));
        await tester.pumpAndSettle();
        await tester.ensureVisible(find.text('Vegetarian'));
        await tester.tap(find.text('Vegetarian').last);
        await tester.pumpAndSettle();

        expect(
          find.byKey(const ValueKey('restriction_vegetarian')),
          findsOneWidget,
        );
      },
    );
  });
}
