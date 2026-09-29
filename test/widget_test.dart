import 'package:cravewise/main.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  testWidgets('welcome, pantry and sample meals are navigable', (tester) async {
    tester.view.physicalSize = const Size(390, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const ProviderScope(child: CraveWiseApp()));

    expect(find.text('Good food starts with what you have.'), findsOneWidget);
    await tester.ensureVisible(find.text('Get started'));
    await tester.tap(find.text('Get started'));
    await tester.pumpAndSettle();

    expect(find.text('A better plate, made simple.'), findsOneWidget);
    await tester.tap(find.byIcon(Icons.kitchen_outlined).last);
    await tester.pumpAndSettle();

    expect(find.text('Start with your pantry.'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'spinach');
    await tester.ensureVisible(find.text('Spinach'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Spinach'));
    await tester.pump();
    expect(find.text('4 selected'), findsOneWidget);

    await tester.tap(find.text('Your needs').last);
    await tester.pumpAndSettle();
    expect(find.text('Make it work for you.'), findsOneWidget);

    await tester.tap(find.text('Meals').last);
    await tester.pumpAndSettle();
    expect(find.text('Golden egg rice bowl'), findsOneWidget);
    expect(find.textContaining('not filtered by your pantry'), findsOneWidget);
  });
}
