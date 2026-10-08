import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/shared/layouts/app_scaffold.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets(
    'selected navigation stays transparent, outlined and emphasized',
    (tester) async {
      tester.view.physicalSize = const Size(320, 844);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);
      String? selected;
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.light,
          home: MediaQuery(
            data: const MediaQueryData(
              size: Size(320, 844),
              disableAnimations: true,
            ),
            child: Scaffold(
              bottomNavigationBar: PrimaryNavigationBar(
                currentRoute: AppRoutes.constraints,
                onSelected: (route) => selected = route,
              ),
            ),
          ),
        ),
      );
      final active = tester.widget<AnimatedContainer>(
        find.byKey(const ValueKey('nav_Your needs_true')),
      );
      final decoration = active.decoration! as BoxDecoration;
      expect(decoration.color, Colors.transparent);
      expect((decoration.border! as Border).top.color, AppPalette.amber);
      expect((decoration.border! as Border).top.width, 1.2);
      expect(active.duration, Duration.zero);
      final label = tester.widget<Text>(
        find.descendant(
          of: find.byKey(const ValueKey('nav_Your needs_true')),
          matching: find.text('Your needs'),
        ),
      );
      expect(label.style!.fontWeight, FontWeight.w800);
      final touch = tester.getRect(find.byType(NavigationDestination).first);
      expect(touch.width, greaterThanOrEqualTo(48));
      expect(touch.height, greaterThanOrEqualTo(48));
    await tester.tap(find.byType(NavigationDestination).last);
      expect(selected, AppRoutes.recommendations);
      expect(tester.takeException(), isNull);
    },
  );
}
