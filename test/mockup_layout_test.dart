import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/core/routing/app_routes.dart';
import 'package:cravewise/main.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:cravewise/shared/widgets/grain_background.dart';
import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

void main() {
  for (final width in [320.0, 360.0, 390.0, 430.0]) {
    testWidgets(
      'all private pages share the mockup theme without overflow at $width',
      (tester) async {
        tester.view.physicalSize = Size(width, 844);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.resetPhysicalSize);
        addTearDown(tester.view.resetDevicePixelRatio);
        final dio = Dio()
          ..httpClientAdapter = MockHttpClientAdapter((options) async {
            if (options.path.endsWith('/preferences')) {
              return MockHttpClientAdapter.jsonResponse({
                'pantry': ['rice', 'egg'],
                'budget': 300,
                'restrictions': ['pork'],
              });
            }
            if (options.path.endsWith('/ingredients')) {
              return MockHttpClientAdapter.jsonResponse([
                ...mockIngredientsJson,
                for (var i = 0; i < 68; i++)
                  {'id': 100 + i, 'name': 'ingredient $i'},
              ]);
            }
            if (options.path.endsWith('/recommendations')) {
              return MockHttpClientAdapter.jsonResponse({
                ...mockRecommendationResponseJson,
                'total_feasible': 18,
                'recommendations': [
                  for (var i = 0; i < 18; i++)
                    {
                      ...(mockRecommendationResponseJson['recommendations']
                                  as List)
                              .first
                          as Map,
                      'id': i + 1,
                      'name': 'Rice meal $i',
                      'instructions': '1. Rinse rice.\n2. Cook until tender.',
                    },
                ],
              });
            }
            if (options.path.endsWith('/me')) {
              return MockHttpClientAdapter.jsonResponse(mockCustomer);
            }
            return MockHttpClientAdapter.jsonResponse(mockSession);
          });
        await tester.pumpWidget(
          ProviderScope(
            overrides: [
              dioProvider.overrideWithValue(dio),
              sessionStoreProvider.overrideWithValue(
                MemorySessionStore('saved'),
              ),
            ],
            child: const CraveWiseApp(),
          ),
        );
        await tester.pumpAndSettle();
        for (final text in [
          'My pantry',
          'Set your needs',
          'Find meals',
          'Settings',
        ]) {
          expect(find.text(text), findsWidgets);
        }
        final active = tester.widget<AnimatedContainer>(
          find.byKey(const ValueKey('nav_Home_true')),
        );
        expect((active.decoration as BoxDecoration).color, Colors.transparent);
        expect(
          ((active.decoration as BoxDecoration).border! as Border).top.color,
          AppPalette.amber,
        );
        expect(active.constraints!.minHeight, 52);
        final navigator = Navigator.of(tester.element(find.text('My pantry')));
        for (final page in [
          (AppRoutes.pantry, 'Your ingredients'),
          (AppRoutes.constraints, 'Set your preferences'),
          (AppRoutes.recommendations, 'Meals for you'),
          (AppRoutes.settings, 'Settings'),
        ]) {
          navigator.pushNamed(page.$1);
          await tester.pumpAndSettle();
          expect(find.text(page.$2), findsWidgets);
          expect(
            find.ancestor(
              of: find.byType(NavigationBar),
              matching: find.byType(GrainBackground),
            ),
            findsOneWidget,
          );
          expect(
            Theme.of(
              tester.element(find.byType(NavigationBar)),
            ).navigationBarTheme.backgroundColor,
            Colors.transparent,
          );
          if (page.$1 == AppRoutes.pantry) {
            await tester.ensureVisible(
              find.byKey(const ValueKey('pantry_view_all')),
            );
            await tester.tap(find.byKey(const ValueKey('pantry_view_all')));
            await tester.pumpAndSettle();
            expect(find.byTooltip('Next page'), findsNothing);
            final list = find.byKey(const ValueKey('pantry_ingredient_list'));
            await tester.ensureVisible(list);
            expect(tester.getSize(list).width, lessThanOrEqualTo(width));
            expect(tester.getSize(list).height, lessThanOrEqualTo(420));
          }
          if (page.$1 == AppRoutes.recommendations) {
            await tester.ensureVisible(find.text('Cooking Instructions').first);
            await tester.tap(find.text('Cooking Instructions').first);
            await tester.pumpAndSettle();
            expect(find.text('Rinse rice.'), findsOneWidget);
            await tester.scrollUntilVisible(
              find.text('Cook until tender.'),
              100,
              scrollable: find.byType(Scrollable).last,
            );
            expect(find.text('Cook until tender.'), findsOneWidget);
            expect(
              find.text('35 min · 2 servings · NT\$1.44 estimated additional'),
              findsOneWidget,
            );
            await tester.tap(find.byTooltip('Close cooking instructions'));
            await tester.pumpAndSettle();
          }
          expect(
            tester.takeException(),
            isNull,
            reason: '${page.$1} at $width',
          );
          navigator.pop();
          await tester.pumpAndSettle();
        }
      },
    );
  }
}
