import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../auth/providers/auth_provider.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../../recommendations/models/recommendation_response.dart';
import '../../recommendations/providers/recommendations_provider.dart';
import '../assistant_evidence.dart';
import '../assistant_service.dart';
import '../culinary_references.dart';
import 'assistant_model_panel.dart';

class RecipeAssistant extends ConsumerStatefulWidget {
  const RecipeAssistant({super.key, required this.meal});
  final MealRecommendation meal;

  @override
  ConsumerState<RecipeAssistant> createState() => _RecipeAssistantState();
}

class _Message {
  const _Message(
    this.text, {
    this.citations = const [],
    this.isQuestion = false,
    this.advice,
    this.answerKind,
  });
  final String text;
  final List<String> citations;
  final bool isQuestion;
  final String? advice;
  final String? answerKind;

  // Only the native response contract can identify this boundary. Older or
  // malformed responses remain intact instead of guessing from model text.
  String? get groundedDetails {
    final prefix = advice;
    if (isQuestion ||
        answerKind == 'conversation' ||
        prefix == null ||
        prefix.trim().isEmpty) {
      return null;
    }
    if (text == prefix) return '';
    if (!text.startsWith('$prefix\n\n')) return null;
    final details = text.substring(prefix.length + 2);
    return details.trim().isEmpty ? null : details;
  }
}

class _RecipeAssistantState extends ConsumerState<RecipeAssistant> {
  final _service = const RecipeAssistantService();
  final _question = TextEditingController();
  final _messages = <_Message>[];
  String? _session;
  String? _scope;
  String? _error;
  String? _retryQuestion;
  bool _opened = false;
  bool _asking = false;
  bool _cancelling = false;
  bool _installed = false;
  String _answerStage = "Preparing your question…";
  String? _activeQuestion;
  final _scroll = ScrollController();
  int _generation = 0;

  String _newSession() {
    final random = Random.secure();
    return List.generate(
      24,
      (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0'),
    ).join();
  }

  void _discard({bool notify = true}) {
    ++_generation;
    final session = _session;
    _session = null;
    _scope = null;
    _opened = false;
    _asking = false;
    _cancelling = false;
    _messages.clear();
    _question.clear();
    _error = null;
    _retryQuestion = null;
    _activeQuestion = null;
    if (session != null) {
      unawaited(_closeSession(session));
    }
    if (notify && mounted) setState(() {});
  }

  Future<void> _closeSession(String session) async {
    try {
      await _service.cancel(session);
    } catch (_) {}
    try {
      await _service.close(session);
    } catch (_) {}
  }

  @override
  void didUpdateWidget(covariant RecipeAssistant oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (!identical(oldWidget.meal, widget.meal)) _discard(notify: false);
  }

  @override
  void dispose() {
    _discard(notify: false);
    _question.dispose();
    _scroll.dispose();
    super.dispose();
  }

  bool _isCurrent(int generation, String session, String scope) {
    if (!mounted ||
        generation != _generation ||
        session != _session ||
        scope != _scope) {
      return false;
    }
    return assistantEvidenceFor(ref, widget.meal)?.scopeKey == scope &&
        ref.read(authProvider).customer != null &&
        !ref.read(recommendationsProvider).isStale;
  }

  Future<void> _ask(String input, {bool retry = false}) async {
    final text = input.trim();
    final evidence = assistantEvidenceFor(ref, widget.meal);
    if (text.isEmpty ||
        evidence == null ||
        !_installed ||
        _asking ||
        ref.read(recommendationsProvider).isStale) {
      return;
    }
    if (_scope != null && _scope != evidence.scopeKey) _discard(notify: false);
    final session = _session ??= _newSession();
    _scope = evidence.scopeKey;
    final generation = ++_generation;
    FocusManager.instance.primaryFocus?.unfocus();
    setState(() {
      _asking = true;
      _answerStage = "Preparing your question…";
      _activeQuestion = text;
      _error = null;
      _retryQuestion = null;
      if (!retry) _messages.add(_Message(text, isQuestion: true));
      _question.clear();
    });
    _scrollToLatest();
    try {
      if (!_opened) {
        await _service.open(session, evidence);
        if (!_isCurrent(generation, session, evidence.scopeKey)) {
          unawaited(_closeSession(session));
          return;
        }
        _opened = true;
      }
      final result = await _service.ask(session, text);
      if (!_isCurrent(generation, session, evidence.scopeKey)) return;
      final answer = result['text'];
      if (answer is! String || answer.trim().isEmpty) {
        throw StateError('Empty answer');
      }
      final citations = result['citations'];
      setState(() {
        _messages.add(
          _Message(
            answer,
            advice: result['advice'] is String
                ? result['advice'] as String
                : null,
            answerKind: result['answer_kind'] is String
                ? result['answer_kind'] as String
                : null,
            citations: citations is List
                ? citations
                      .whereType<String>()
                      .where(evidence.sources.containsKey)
                      .toSet()
                      .toList()
                : const [],
          ),
        );
      });
    } catch (_) {
      if (_isCurrent(generation, session, evidence.scopeKey)) {
        if (!_opened) {
          _session = null;
          _scope = null;
        }
        setState(() {
          _error = 'Could not answer this question. Please try again.';
          _retryQuestion = text;
          _asking = false;
          _activeQuestion = null;
        });
      }
    } finally {
      if (_isCurrent(generation, session, evidence.scopeKey)) {
        setState(() {
          _asking = false;
          _activeQuestion = null;
        });
        _scrollToLatest();
      }
    }
  }

  Future<void> _cancelAnswer() async {
    final session = _session;
    final question = _activeQuestion;
    if (session == null || !_asking || _cancelling) return;
    final generation = ++_generation;
    final wasOpened = _opened;
    setState(() {
      _cancelling = true;
      _retryQuestion = question;
      _error = 'Answer cancelled. You can try again.';
      _activeQuestion = null;
    });
    try {
      if (wasOpened) {
        await _service.cancel(session);
      } else {
        _session = null;
        _scope = null;
        await _closeSession(session);
      }
    } catch (_) {
      // The pending response is already invalidated locally.
    } finally {
      if (mounted && _generation == generation) {
        setState(() {
          _asking = false;
          _cancelling = false;
        });
      }
    }
  }

  void _scrollToLatest() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && _scroll.hasClients) {
        _scroll.jumpTo(_scroll.position.maxScrollExtent);
      }
    });
  }

  String _sourceLabel(String id) {
    if (id.startsWith('G')) return 'Cooking reference';
    if (RegExp(r'^S[0-9]+$').hasMatch(id)) return 'Step ${id.substring(1)}';
    if (RegExp(r'^I[0-9]+$').hasMatch(id)) {
      return 'Ingredient ${id.substring(1)}';
    }
    return switch (id) {
      'B' => 'Budget',
      'P' => 'Pantry',
      'D' => 'Dietary filters',
      'I' => 'Ingredients',
      'R' => 'Recipe result',
      _ => 'Recipe source',
    };
  }

  String _readableAnswer(String text) => text.replaceAllMapped(
    RegExp(r'\[([BPDRI]|[SIG][0-9]+)\]'),
    (match) => '[${_sourceLabel(match.group(1)!)}]',
  );

  Widget _answerBody(_Message message, TextTheme theme) {
    final details = message.groundedDetails;
    if (details == null) return SelectableText(_readableAnswer(message.text));
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('General cooking advice', style: theme.labelMedium),
        const SizedBox(height: 4),
        SelectableText(_readableAnswer(message.advice!)),
        if (details.isNotEmpty) ...[
          const SizedBox(height: 12),
          SelectableText(_readableAnswer(details)),
        ],
      ],
    );
  }

  void _showSource(String id, String text, String answer) {
    final guide = culinaryReferences[id] == text ? text.split('\n') : null;
    var excerpt = guide?[1] ?? text;
    if (guide != null && guide.length == 6) {
      for (final translation in guide.getRange(3, 5)) {
        if (answer.contains(translation)) {
          excerpt = translation;
          break;
        }
      }
    }
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(_sourceLabel(id)),
        content: SingleChildScrollView(
          child: SelectableText(
            guide == null ? text : '$excerpt\n\n${guide[2]}',
          ),
        ),
        actions: [
          if (guide != null)
            TextButton.icon(
              icon: const Icon(Icons.open_in_new, size: 16),
              label: const Text('Read publication'),
              onPressed: () async {
                var opened = false;
                try {
                  opened = await launchUrl(
                    Uri.parse(guide.last),
                    mode: LaunchMode.externalApplication,
                  );
                } on PlatformException {
                  opened = false;
                }
                if (!opened && context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(
                      content: Text('Could not open the publication.'),
                    ),
                  );
                }
              },
            ),
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(authProvider, (previous, next) {
      if (previous?.customer?.id != next.customer?.id ||
          next.customer == null ||
          next.bootstrapping) {
        _discard();
      }
    });
    ref.listen(pantryProvider, (previous, next) {
      if (previous != next) _discard();
    });
    ref.listen(constraintsProvider, (previous, next) {
      if (previous != next) _discard();
    });
    ref.listen(recommendationsProvider, (previous, next) {
      if (next.isStale ||
          previous?.generation != next.generation ||
          !identical(previous?.response, next.response)) {
        _discard();
      }
    });
    final evidence = assistantEvidenceFor(ref, widget.meal);
    final available =
        evidence != null &&
        ref.watch(authProvider).customer != null &&
        !ref.watch(recommendationsProvider).isStale;
    final theme = Theme.of(context).textTheme;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Row(
          children: [
            Expanded(
              child: Text('Ask Tony (experimental)', style: theme.titleLarge),
            ),
            IconButton(
              tooltip: 'Close Ask Tony',
              onPressed: () => Navigator.pop(context),
              icon: const Icon(Icons.close),
            ),
          ],
        ),
        Expanded(
          child: ListView(
            controller: _scroll,
            children: [
              AssistantModelPanel(
                compact: true,
                generating: _asking,
                onStatus: (status) {
                  final installed =
                      status['supported'] == true &&
                      status['installed'] == true;
                  final stage = status['stage'] == 'answering'
                      ? status['message'] as String?
                      : null;
                  if (mounted &&
                      (_installed != installed ||
                          (stage != null &&
                              _asking &&
                              stage != _answerStage))) {
                    setState(() {
                      _installed = installed;
                      if (stage != null && _asking) _answerStage = stage;
                    });
                  }
                },
              ),
              const SizedBox(height: 12),
              if (!available)
                const Text(
                  'Recipe context is unavailable or out of date. Refresh your recipes to ask a question.',
                )
              else if (_messages.isEmpty && _installed)
                const Text(
                  'Ask about this recipe, ingredients, or cooking tips.',
                ),
              if (available)
                for (final message in _messages)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            if (!message.isQuestion) ...[
                              const CircleAvatar(
                                radius: 16,
                                backgroundImage: AssetImage(
                                  'backend/research/phase3a/tony_triceps.jpg',
                                ),
                              ),
                              const SizedBox(width: 8),
                            ],
                            Text(
                              message.isQuestion ? 'You' : 'Tony',
                              style: theme.labelLarge,
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Semantics(
                          liveRegion: !message.isQuestion,
                          child: _answerBody(message, theme),
                        ),
                        if (message.citations.isNotEmpty)
                          Wrap(
                            spacing: 4,
                            children: [
                              for (final id in message.citations)
                                TextButton.icon(
                                  onPressed: () =>
                                      _showSource(id, evidence.sources[id]!, message.text),
                                  icon: const Icon(
                                    Icons.article_outlined,
                                    size: 16,
                                  ),
                                  label: Text(_sourceLabel(id)),
                                ),
                            ],
                          ),
                      ],
                    ),
                  ),
              if (_asking)
                Semantics(
                  liveRegion: true,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(_answerStage),
                      const SizedBox(height: 8),
                      const LinearProgressIndicator(),
                    ],
                  ),
                ),
              if (_error != null)
                Semantics(
                  liveRegion: true,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(_error!),
                      TextButton(
                        onPressed: _asking || _retryQuestion == null
                            ? null
                            : () => _ask(_retryQuestion!, retry: true),
                        child: const Text('Retry'),
                      ),
                    ],
                  ),
                ),
              if (_messages.isNotEmpty && !_asking)
                Align(
                  alignment: Alignment.centerLeft,
                  child: TextButton(
                    onPressed: _discard,
                    child: const Text('Clear conversation'),
                  ),
                ),
            ],
          ),
        ),
        if (available && _installed) ...[
          const SizedBox(height: 8),
          Row(
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              Expanded(
                child: TextField(
                  controller: _question,
                  enabled: !_asking,
                  textInputAction: TextInputAction.send,
                  minLines: 1,
                  maxLines: 3,
                  maxLength: 300,
                  inputFormatters: [
                    TextInputFormatter.withFunction(
                      (oldValue, newValue) =>
                          newValue.text.length <= 300 ? newValue : oldValue,
                    ),
                  ],
                  decoration: const InputDecoration(
                    labelText: 'Your question',
                    hintText: 'Ask about ingredients or steps',
                  ),
                  onSubmitted: _asking ? null : _ask,
                ),
              ),
              const SizedBox(width: 8),
              Padding(
                padding: const EdgeInsets.only(bottom: 22),
                child: FilledButton(
                  style: FilledButton.styleFrom(
                    minimumSize: const Size(64, 48),
                  ),
                  onPressed: _cancelling
                      ? null
                      : _asking
                      ? _cancelAnswer
                      : () => _ask(_question.text),
                  child: Text(_asking ? 'Cancel' : 'Ask'),
                ),
              ),
            ],
          ),
        ],
      ],
    );
  }
}
