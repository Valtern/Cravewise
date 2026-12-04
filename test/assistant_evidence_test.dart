import 'dart:async';

import 'package:cravewise/core/network/api_client.dart';
import 'package:cravewise/modules/assistant/assistant_evidence.dart';
import 'package:cravewise/modules/assistant/assistant_service.dart';
import 'package:cravewise/modules/assistant/widgets/assistant_model_panel.dart';
import 'package:cravewise/modules/auth/models/customer.dart';
import 'package:cravewise/modules/auth/providers/auth_provider.dart';
import 'package:cravewise/modules/constraints/models/meal_constraints.dart';
import 'package:cravewise/modules/constraints/providers/constraints_provider.dart';
import 'package:cravewise/modules/pantry/models/pantry_ingredient.dart';
import 'package:cravewise/modules/pantry/providers/pantry_provider.dart';
import 'package:cravewise/modules/recommendations/models/recommendation_response.dart';
import 'package:cravewise/modules/recommendations/providers/recommendations_provider.dart';
import 'package:cravewise/modules/recommendations/widgets/cooking_instructions_sheet.dart';
import 'package:cravewise/shared/theme/app_theme.dart';
import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'test_helpers.dart';

const _channel = MethodChannel('com.cravewise.cravewise/recipeAssistant');
const _assistant = RecipeAssistantService();

class _TestAuth extends AuthController {
  _TestAuth(super.ref) {
    useAccount(1);
  }

  @override
  Future<void> bootstrap() async {}

  void useAccount(int? id) {
    state = AuthState(
      customer: id == null
          ? null
          : Customer(id: id, name: 'Alex', email: 'alex@example.com'),
    );
  }
}

class _ContainerRef implements WidgetRef {
  _ContainerRef(this.container);

  final ProviderContainer container;

  @override
  T read<T>(ProviderListenable<T> provider) => container.read(provider);

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  final binding = TestWidgetsFlutterBinding.ensureInitialized();
  testWidgets(
    'review import shows progress, cancellation and verification errors',
    (tester) async {
      binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      var status = <String, dynamic>{
        'supported': true,
        'installed': false,
        'canImportReview': true,
      };
      final calls = <String>[];
      final messenger = binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(_channel, (call) async {
        calls.add(call.method);
        if (call.method == 'status') return status;
        if (call.method == 'importReview') {
          status = {
            'supported': true,
            'canImportReview': true,
            'downloading': true,
            'stage': 'importing',
            'received': 5,
            'total': 10,
          };
        }
        if (call.method == 'cancelDownload') {
          status = {
            'supported': true,
            'canImportReview': true,
            'stage': 'error',
            'message':
                'The review model failed verification. Try another file.',
          };
        }
        return null;
      });
      addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
      await tester.pumpWidget(
        const MaterialApp(home: Scaffold(body: AssistantModelPanel())),
      );
      await tester.pump();
      expect(find.text('Download 1.12 GB'), findsOneWidget);
      await tester.tap(find.text('Import review model file. 986 MB'));
      await tester.pump();
      await tester.pump();
      expect(calls, contains('importReview'));
      expect(find.text('Importing model: 50%'), findsOneWidget);
      expect(find.bySemanticsLabel('Model import progress'), findsOneWidget);
      await tester.tap(find.text('Cancel model transfer'));
      await tester.pump();
      await tester.pump();
      expect(calls, contains('cancelDownload'));
      expect(
        find.text('The review model failed verification. Try another file.'),
        findsOneWidget,
      );
    },
  );

  testWidgets(
    'review import appears only when available and no model is installed',
    (tester) async {
      binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      var status = <String, dynamic>{
        'supported': false,
        'canImportReview': true,
      };
      final messenger = binding.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(_channel, (call) async => status);
      addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
      await tester.pumpWidget(
        const MaterialApp(home: Scaffold(body: AssistantModelPanel())),
      );
      await tester.pump();
      expect(find.text('Import review model file. 986 MB'), findsNothing);
      status = {
        'supported': true,
        'installed': true,
        'reviewModel': true,
        'canImportReview': true,
      };
      binding.handleAppLifecycleStateChanged(AppLifecycleState.paused);
      binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
      await tester.pump();
      expect(find.text('Import review model file. 986 MB'), findsNothing);
      expect(
        find.text('Review model ready on this device. 986 MB.'),
        findsOneWidget,
      );
    },
  );
  testWidgets('installed model exposes a reachable composer above navigation', (
    tester,
  ) async {
    binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(384, 832);
    tester.view.padding = FakeViewPadding(bottom: 48);
    addTearDown(tester.view.reset);
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter(
        (_) async =>
            MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
      );
    final container = ProviderContainer(
      overrides: [
        dioProvider.overrideWithValue(dio),
        authProvider.overrideWith(_TestAuth.new),
      ],
    );
    addTearDown(container.dispose);
    final messenger = binding.defaultBinaryMessenger;
    messenger.setMockMethodCallHandler(
      _channel,
      (call) async => call.method == 'status'
          ? {'supported': true, 'installed': true}
          : null,
    );
    addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));
    expect(container.read(authProvider).customer?.id, 1);
    await tester.runAsync(
      () => container
          .read(recommendationsProvider.notifier)
          .fetchRecommendations(),
    );
    final meal = container.read(recommendationsProvider).visibleMeals.single;
    expect(assistantEvidenceFor(_ContainerRef(container), meal), isNotNull);
    await tester.pumpWidget(
      UncontrolledProviderScope(
        container: container,
        child: MaterialApp(
          theme: AppTheme.light,
          home: Scaffold(body: CookingInstructionsSheet(meal: meal)),
        ),
      ),
    );
    await tester.ensureVisible(find.text('Ask Tony'));
    await tester.tap(find.text('Ask Tony'));
    await tester.pumpAndSettle();
    expect(tester.takeException(), isNull);
    final field = find.byType(TextField);
    expect(find.text('Model ready on this device.'), findsOneWidget);
    expect(field, findsOneWidget);
    expect(tester.getBottomRight(field).dy, lessThan(832 - 48));
    await tester.tap(field);
    expect(tester.testTextInput.isVisible, isTrue);
    expect(find.text('Ask'), findsOneWidget);
  });
  test('evidence stays bound to the applied request and exact meal', () async {
    final responseStarted = Completer<RequestOptions>();
    final response = Completer<ResponseBody>();
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) {
        responseStarted.complete(options);
        return response.future;
      });
    final container = ProviderContainer(
      overrides: [
        dioProvider.overrideWithValue(dio),
        authProvider.overrideWith(_TestAuth.new),
      ],
    );
    addTearDown(container.dispose);
    final auth = container.read(authProvider.notifier) as _TestAuth;
    final constraints = container.read(constraintsProvider.notifier);
    constraints.restore(
      const MealConstraints(budget: 120, restrictions: {'soy'}),
    );
    container.read(pantryProvider.notifier)
      ..toggle('egg')
      ..toggle('rice');

    final ref = _ContainerRef(container);
    final fetch = container
        .read(recommendationsProvider.notifier)
        .fetchRecommendations();
    final submitted = (await responseStarted.future).data as Map;
    constraints.setBudget(80);
    response.complete(
      MockHttpClientAdapter.jsonResponse(mockRecommendationResponseJson),
    );
    await fetch;
    expect(submitted['budget'], 120);
    expect(submitted['available_ingredients'], ['egg', 'rice']);
    expect(submitted['restrictions'], ['soy']);
    final meal = container.read(recommendationsProvider).visibleMeals.single;
    expect(assistantEvidenceFor(ref, meal), isNull);

    constraints.setBudget(120);
    final evidence = assistantEvidenceFor(ref, meal)!;
    final request = evidence.response['request'] as Map;
    expect(evidence.sources['G2'], contains('University of Vermont Extension'));
    expect(evidence.sources['I'], isNot(contains('cooking reference')));
    expect(request['budget'], 120);
    expect(request['available_ingredients'], ['egg', 'rice']);
    expect(request['restrictions'], ['soy']);
    expect(() => request['budget'] = 0, throwsUnsupportedError);
    expect(
      () => (request['restrictions'] as List).clear(),
      throwsUnsupportedError,
    );
    expect(evidence.response['as_of'], 'unknown');
    expect(evidence.sources['D'], contains('exclude soy'));
    expect(evidence.sources['P'], contains('Pantry quantities are unverified'));
    expect(
      assistantEvidenceFor(
        ref,
        const MealRecommendation(
          id: 70,
          name: 'Rice egg congee',
          description: '',
          prepMinutes: null,
          servings: null,
          cuisine: '',
          tags: [],
          coveredIngredients: [],
          missingIngredients: [],
          estimatedAdditionalCost: null,
        ),
      ),
      isNull,
    );
    auth.useAccount(2);
    expect(evidence.isCurrent, isFalse);
    expect(assistantEvidenceFor(ref, meal), isNull);
  });

  test('incomplete prices and source wording survive native transport', () async {
    debugDefaultTargetPlatformOverride = TargetPlatform.android;
    addTearDown(() => debugDefaultTargetPlatformOverride = null);
    final revision = List.filled(64, 'a').join();
    final dio = Dio()
      ..httpClientAdapter = MockHttpClientAdapter((options) async {
        if (!options.path.endsWith('/incomplete-costs')) {
          return MockHttpClientAdapter.jsonResponse({
            ...mockRecommendationResponseJson,
            'confirmed_price_revision': revision,
          });
        }
        return MockHttpClientAdapter.jsonResponse({
          'total_unresolved': 1,
          'catalog_revision': 'incomplete-revision',
          'confirmed_price_revision': revision,
          'recipes': [
            {
              'id': 117,
              'name': 'Rice pancakes',
              'instructions':
                  '1. Stir the batter until smooth.\n'
                  '   - Keep the lid off.\n2. Rest for 5 minutes.\nSource: Test cookbook',
              'attribution': {'source': 'wikibooks', 'revision_id': '987'},
              'covered_ingredients': [],
              'missing_ingredients': [
                {
                  'name': 'rice flour',
                  'source_measure': '1 heaped cup',
                  'estimated_cost': '12',
                  'pricing': {
                    'evidence_class': 'modeled',
                    'basis': 'modeled_reference',
                    'modeled_on': '2026-12-01',
                    'price_id': 37,
                  },
                },
                {
                  'name': 'water',
                  'unit': 'ml',
                  'cost_unavailable_reason': 'unknown_quantity',
                },
                {
                  'name': 'garlic',
                  'source_measure': '2 cloves garlic',
                  'related_forms': ['garlic powder'],
                },
              ],
              'estimated_additional_cost': null,
              'known_subtotal': '12',
            },
          ],
        });
      });
    final container = ProviderContainer(
      overrides: [
        dioProvider.overrideWithValue(dio),
        authProvider.overrideWith(_TestAuth.new),
        pantryCatalogProvider.overrideWith(
          (_) async => const [
            PantryIngredient(
              id: 7,
              name: 'garlic',
              category: 'Vegetables',
              aliases: ['garlic clove'],
            ),
          ],
        ),
      ],
    );
    addTearDown(container.dispose);
    final auth = container.read(authProvider.notifier) as _TestAuth;
    final calls = <MethodCall>[];
    await container.read(pantryCatalogProvider.future);
    final messenger = binding.defaultBinaryMessenger;
    final askStarted = Completer<void>();
    final openStarted = Completer<void>();
    final lateAnswer = Completer<Map<String, dynamic>>();
    final lateOpen = Completer<void>();
    String? ranking;
    messenger.setMockMethodCallHandler(_channel, (call) async {
      calls.add(call);
      if (call.method == 'open') {
        ranking = call.arguments['meal']['evidence']['R'] as String;
        if (call.arguments['session'] == 'opening') {
          openStarted.complete();
          await lateOpen.future;
        }
      }
      if (call.method != 'ask') return null;
      if (call.arguments['question'] == 'pending') {
        askStarted.complete();
        return lateAnswer.future;
      }
      return {
        'text': '[R] $ranking',
        'citations': ['R', 'R', 'S999'],
      };
    });
    addTearDown(() => messenger.setMockMethodCallHandler(_channel, null));

    final ref = _ContainerRef(container);
    final controller = container.read(recommendationsProvider.notifier);
    await controller.fetchRecommendations();
    final page = await controller.fetchIncompleteCosts(limit: 25, offset: 0);
    final meal = page.recipes.single;
    final evidence = assistantEvidenceFor(ref, meal)!;
    expect(evidence.sources['I1'], 'rice flour (1 heaped cup)');
    expect(evidence.sources['I2'], 'water (Quantity unspecified)');
    expect(
      evidence.sources['I3'],
      'garlic (2 cloves garlic). Related forms: garlic powder. Preparation and amounts differ; these do not count as pantry matches. Catalog category: Vegetables. Catalog search names: garlic clove.',
    );
    expect(
      evidence.sources['S1'],
      'Stir the batter until smooth.\nKeep the lid off.',
    );
    expect(evidence.sources['S2'], 'Rest for 5 minutes.');
    expect(evidence.sources['S3'], isNull);
    expect(
      evidence.sources['B'],
      allOf(
        contains('Total additional cost is unavailable'),
        contains('NT\$12 known subtotal'),
        contains('modeled 2026-12-01'),
        contains('reference 37'),
        contains('water: cost unavailable (quantity unspecified)'),
      ),
    );
    expect(evidence.meal['attribution']['revision_id'], '987');
    expect(evidence.response['price_revision'], revision);
    expect(evidence.sources['R'], contains('Its full cost is unknown'));
    await _assistant.open('answering', evidence);
    expect(calls.first.arguments, {
      'session': 'answering',
      'meal': evidence.meal,
      'response': evidence.response,
    });
    expect(await _assistant.ask('answering', 'Does this fit?'), {
      'text': '[R] ${evidence.sources['R']}',
      'citations': ['R'],
    });

    final open = expectLater(
      _assistant.open('opening', evidence),
      throwsStateError,
    );
    await openStarted.future;
    final constraints = container.read(constraintsProvider.notifier);
    constraints.setBudget(80);
    lateOpen.complete();
    await open;
    expect(evidence.isCurrent, isFalse);
    constraints.setBudget(100);
    expect(assistantEvidenceFor(ref, meal), isNull);
    final refreshed = await controller.fetchIncompleteCosts(
      limit: 25,
      offset: 0,
    );
    final renewed = assistantEvidenceFor(ref, refreshed.recipes.single)!;
    expect(renewed.scopeKey, isNot(evidence.scopeKey));
    await _assistant.open('after-edit', renewed);
    final ask = expectLater(
      _assistant.ask('after-edit', 'pending'),
      throwsStateError,
    );
    await askStarted.future;
    auth.useAccount(null);
    lateAnswer.complete({
      'text': '[I] Private answer',
      'citations': ['I'],
    });
    await ask;
    expect(renewed.isCurrent, isFalse);
    expect(
      calls
          .where((call) => call.method == 'close')
          .map((call) => call.arguments['session']),
      containsAll(['answering', 'opening', 'after-edit']),
    );
  });

  test('unsupported platform exposes a complete fallback status', () async {
    debugDefaultTargetPlatformOverride = TargetPlatform.windows;
    addTearDown(() => debugDefaultTargetPlatformOverride = null);
    expect(await _assistant.status(), {
      'supported': false,
      'installed': false,
      'downloading': false,
      'received': 0,
      'total': 0,
      'message': isA<String>(),
      'stage': 'unsupported',
    });
    await _assistant.close('unused');
  });
}
