import 'dart:convert';
import 'dart:io';

import 'package:cravewise/modules/recommendations/models/cooking_instructions.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instruction_block.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instructions_sheet.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

List<Map<String, dynamic>> catalog() => [
  for (final file in [
    'real_catalog.json',
    'discovery_catalog.json',
    'practical_catalog.json',
    'professional_catalog.json',
  ])
    ...((jsonDecode(File('backend/app/data/$file').readAsStringSync())
                as Map<String, dynamic>)['recipes']
            as List)
        .cast<Map<String, dynamic>>()
        .map((row) => row['data'] as Map<String, dynamic>),
];
// List markers are layout; retain all method words, figures and punctuation.
String words(String text) => text
    .replaceAll(RegExp(r'^\s*(?:\d{1,3}[.):]?|[-*•])\s+', multiLine: true), '')
    .replaceAll(RegExp(r'\s+'), ' ')
    .trim();
List<InstructionBlock> steps(String text) => formatCookingInstructions(
  text,
).where((b) => b.kind == InstructionKind.step).toList();

void main() {
  test('unpunctuated source ordinals never consume leading measures', () {
    for (final measure in [
      '100 g flour',
      '1 cup water',
      '2 eggs',
      '15 minutes resting',
      '1 in ginger',
    ]) {
      expect(formatCookingInstructions(measure).single.text, measure);
    }
    expect(
      steps(
        '1 Place in a bowl.\n2 While it cools, prepare the sauce.',
      ).map((b) => b.number),
      [1, 2],
    );
  });
  test('all 307 pinned methods retain every word and its source order', () {
    final recipes = catalog();
    expect(recipes.length, 307);
    for (final recipe in recipes) {
      final original = recipe['instructions'] as String;
      final blocks = formatCookingInstructions(original);
      expect(
        words(blocks.map((b) => b.text).join('\n')),
        words(original),
        reason: recipe['name'] as String,
      );
      expect(blocks.every((b) => b.text.isNotEmpty), isTrue);
    }
  });

  test('numbered methods keep authored ordinals and wrapped continuations', () {
    final blocks = formatCookingInstructions(
      '1. Heat to 180°C.\n   Bake for 20–25 minutes.\n2) Add 1.5 tsp salt.\n4. Serve.',
    );
    expect(blocks.map((b) => b.number), [1, 2, 4]);
    expect(blocks.first.text, 'Heat to 180°C.\nBake for 20–25 minutes.');
    expect(blocks[1].text, 'Add 1.5 tsp salt.');
    final uniformlyIndented = steps('  1. Mix.\n  2. Bake.');
    expect(uniformlyIndented.map((b) => b.number), [1, 2]);
    expect(steps('Step 1: Mix.\r\nStep 2: Bake.').map((b) => b.text), [
      'Mix.',
      'Bake.',
    ]);
  });

  test(
    'paragraphs and nested bullets preserve boundaries without double numbering',
    () {
      final blocks = formatCookingInstructions(
        'Mix gently.\n\nBake.\n  - Check the centre.\n  * Cool before removing.\nServe.',
      );
      expect(blocks.map((b) => b.kind), [
        InstructionKind.step,
        InstructionKind.step,
        InstructionKind.bullet,
        InstructionKind.bullet,
        InstructionKind.step,
      ]);
      expect(blocks.map((b) => b.number), [1, 2, null, null, 3]);
      expect(steps('* Mix.\n* Bake.').map((b) => b.number), [1, 2]);
    },
  );

  test(
    'headings, ingredient lists and source metadata are never cooking steps',
    () {
      final blocks = formatCookingInstructions(
        'Ingredients:\n100 g flour\n- Water\n## Method\n1. Mix.\n== Assembly ==\n2. Bake.\n\nAdapted from Wikibooks contributors: https://en.wikibooks.org/example\nLicense: CC BY-SA\nChanges: none\nContributor credit\nIngredient composition varies; withheld for egg restrictions.',
      );
      expect(
        blocks.where((b) => b.kind == InstructionKind.step).map((b) => b.text),
        ['Mix.', 'Bake.'],
      );
      expect(blocks.last.kind, InstructionKind.note);
      expect(blocks.where((b) => b.kind == InstructionKind.source).length, 4);
      expect(
        blocks
            .where((b) => b.kind == InstructionKind.heading)
            .map((b) => b.text),
        ['Method', 'Assembly'],
      );
      expect(
        steps(
          'Waffles:\nMain recipe: Thin Waffles\nMix eggs.\nBake.',
        ).map((b) => b.text),
        ['Mix eggs.', 'Bake.'],
      );
    },
  );

  test('source warnings and timing stay separate and plain blocks stay intact', () {
    expect(
      steps(
        'Source: Family cookbook\nCredit: Author\nIngredients:\nFlour\nMethod:\n1. Mix.',
      ).single.text,
      'Mix.',
    );
    final blocks = formatCookingInstructions(
      'Whip cream.\nChill for 4–6 hours.\n\nSource warnings: Use within 24 hours.\nDo not keep longer.\n\nTiming: 30 minutes active work.',
    );
    expect(blocks.map((b) => b.kind), [
      InstructionKind.step,
      InstructionKind.step,
      InstructionKind.note,
      InstructionKind.note,
    ]);
    expect(
      blocks[2].text,
      'Source warnings: Use within 24 hours.\nDo not keep longer.',
    );
    const plain =
        'Add 1.5 tsp salt. Heat to 180°C; cook until done. Chill for 4–6 hours.';
    expect(
      formatCookingInstructions(plain).map((b) => b.text).join(' '),
      plain,
    );
    expect(
      formatCookingInstructions(
        'The mixture is ready. It should be smooth.',
      ).single.kind,
      InstructionKind.paragraph,
    );
    expect(formatCookingInstructions(' \r\n '), isEmpty);
    final warningAfterCredits = formatCookingInstructions(
      'Heat.\nLicense: Example\nSource warnings: Cool before opening.\nDo not keep longer.',
    );
    expect(warningAfterCredits.last.kind, InstructionKind.note);
    expect(warningAfterCredits.last.text, contains('Do not keep longer.'));
  });

  test('real mousse warnings and multi-section cake retain their ordering', () {
    final recipes = catalog();
    final mousse = recipes.firstWhere((r) => r['name'] == 'Chocolate Mousse');
    final blocks = formatCookingInstructions(mousse['instructions'] as String);
    expect(blocks.where((b) => b.kind == InstructionKind.step).length, 8);
    expect(
      blocks
          .where((b) => b.kind == InstructionKind.note)
          .map((b) => b.text)
          .join(' '),
      contains('within 24 hours'),
    );
    final cake = recipes.firstWhere(
      (r) => r['name'] == 'Russian-style Waffle Cake',
    );
    final cakeBlocks = formatCookingInstructions(
      cake['instructions'] as String,
    );
    expect(
      cakeBlocks
          .where((b) => b.kind == InstructionKind.heading)
          .map((b) => b.text),
      ['Waffles:', 'Caramel:', 'Assembly:'],
    );
    expect(
      cakeBlocks
          .where((b) => b.kind == InstructionKind.step)
          .map((b) => b.text)
          .join(' '),
      contains('Do not try to open a hot can.'),
    );
  });

  Future<void> mount(
    WidgetTester tester,
    String instructions, {
    double scale = 1,
  }) async {
    tester.view.physicalSize = const Size(320, 844);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);
    final meal = MealRecommendation.fromJson({
      'id': 1,
      'name': 'Reviewed recipe',
      'instructions': instructions,
      'covered_ingredients': [],
      'missing_ingredients': [],
      'estimated_additional_cost': '0',
      'servings': 2,
      'prep_minutes': 20,
    });
    await tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: AppTheme.light,
          builder: (context, child) => MediaQuery(
            data: MediaQuery.of(
              context,
            ).copyWith(textScaler: TextScaler.linear(scale)),
            child: child!,
          ),
          home: Scaffold(
            body: Builder(
              builder: (context) => TextButton(
                onPressed: () => CookingInstructionsSheet.show(context, meal),
                child: const Text('Open recipe'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Open recipe'));
    await tester.pumpAndSettle();
  }

  testWidgets(
    '320-pixel cooking sheet supports large text and separate notices',
    (tester) async {
      await mount(
        tester,
        '1. Heat to 180°C.\n2. Bake for 20–25 minutes.\n\nWarning: Cool before opening.\n\nSource: USDA https://fns-prod.azureedge.us/recipe\nSource publication: USDA',
        scale: 1.8,
      );
      final scrollable = find
          .descendant(
            of: find.byType(CookingInstructionsSheet),
            matching: find.byType(Scrollable),
          )
          .first;
      await tester.scrollUntilVisible(
        find.text('Warning: Cool before opening.'),
        250,
        scrollable: scrollable,
      );
      expect(find.text('Warning: Cool before opening.'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('Source and credits').hitTestable(),
        200,
        scrollable: scrollable,
      );
      expect(find.text('Source publication: USDA'), findsNothing);
      await tester.tap(find.text('Source and credits'));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.text('Source publication: USDA'),
        200,
        scrollable: scrollable,
      );
      expect(find.text('Source publication: USDA'), findsOneWidget);
      expect(tester.takeException(), isNull);
      await tester.drag(scrollable, const Offset(0, 2000));
      await tester.pumpAndSettle();
      await tester.scrollUntilVisible(
        find.byTooltip('Close cooking instructions'),
        -400,
        scrollable: scrollable,
      );
      await tester.tap(find.byTooltip('Close cooking instructions'));
      await tester.pumpAndSettle();
      expect(find.byType(CookingInstructionsSheet), findsNothing);
    },
  );

  testWidgets('a replaced recipe updates cached instruction blocks', (
    tester,
  ) async {
    Future<void> show(String instructions) => tester.pumpWidget(
      ProviderScope(
        child: MaterialApp(
          theme: AppTheme.light,
          home: Scaffold(
            body: CookingInstructionsSheet(
              meal: MealRecommendation.fromJson({
                'id': 1,
                'name': 'Recipe',
                'instructions': instructions,
                'covered_ingredients': [],
                'missing_ingredients': [],
              }),
            ),
          ),
        ),
      ),
    );
    await show('Mix eggs.\nBake.');
    await tester.pumpAndSettle();
    expect(find.text('Mix eggs.'), findsOneWidget);
    await show('Wash rice.\nSimmer.');
    await tester.pumpAndSettle();
    expect(find.text('Mix eggs.'), findsNothing);
    expect(find.text('Wash rice.'), findsOneWidget);
    expect(find.text('Simmer.'), findsOneWidget);
    await tester.longPress(find.text('Wash rice.'));
    await tester.pumpAndSettle();
    expect(find.text('Copy'), findsOneWidget);
  });

  testWidgets('long method remains lazy and its final instruction is reachable', (
    tester,
  ) async {
    final instructions = List.generate(
      300,
      (i) =>
          '${i + 1}. Cook stage ${i + 1} gently, retaining the authored quantity, temperature and safety instruction.',
    ).join('\n');
    await mount(tester, instructions);
    expect(
      find.byType(CookingInstructionBlock).evaluate().length,
      lessThan(12),
    );
    final scrollable = find
        .descendant(
          of: find.byType(CookingInstructionsSheet),
          matching: find.byType(Scrollable),
        )
        .first;
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('cooking_block_299')),
      700,
      scrollable: scrollable,
      maxScrolls: 150,
    );
    expect(
      find.text(
        'Cook stage 300 gently, retaining the authored quantity, temperature and safety instruction.',
      ),
      findsOneWidget,
    );
    expect(
      find.byType(CookingInstructionBlock).evaluate().length,
      lessThan(12),
    );
    expect(tester.takeException(), isNull);
  });
}
