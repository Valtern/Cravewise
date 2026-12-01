import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/shared/layouts/app_scaffold.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('navigation fits large text and remains actionable', (
    tester,
  ) async {
    tester.view.physicalSize = const Size(320, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    String? selected;
    await tester.pumpWidget(
      MaterialApp(
        home: MediaQuery(
          data: const MediaQueryData(
            size: Size(320, 844),
            textScaler: TextScaler.linear(2),
            disableAnimations: true,
          ),
          child: Scaffold(
            bottomNavigationBar: PrimaryNavigationBar(
              currentRoute: AppRoutes.pantry,
              onSelected: (route) => selected = route,
            ),
          ),
        ),
      ),
    );
    expect(tester.takeException(), isNull);
    for (final label in ['Home', 'Pantry', 'Your needs', 'Meals']) {
      expect(find.text(label), findsWidgets);
    }
    await tester.tap(find.byType(NavigationDestination).last);
    expect(selected, AppRoutes.recommendations);
  });
}
