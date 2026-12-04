import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import 'assistant_evidence.dart';

class RecipeAssistantService {
  const RecipeAssistantService();

  static const _channel = MethodChannel(
    'com.cravewise.cravewise/recipeAssistant',
  );
  static const _unavailableStatus = <String, dynamic>{
    'supported': false,
    'installed': false,
    'downloading': false,
    'received': 0,
    'total': 0,
    'message': 'The recipe assistant is unavailable on this device.',
    'stage': 'unsupported',
  };
  static _RecipeSession? _session;

  bool get _isAndroid =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  Future<Map<String, dynamic>> status() async {
    if (!_isAndroid) return _unavailableStatus;
    try {
      final status = await _channel.invokeMapMethod<String, dynamic>('status');
      if (status == null) return _unavailableStatus;
      return {
        'supported': status['supported'] == true,
        'installed': status['installed'] == true,
        'downloading': status['downloading'] == true,
        'canImportReview': status['canImportReview'] == true,
        'reviewModel': status['reviewModel'] == true,
        'received': status['received'] is int ? status['received'] : 0,
        'total': status['total'] is int ? status['total'] : 0,
        'message': status['message'] is String ? status['message'] : '',
        'stage': status['stage'] is String ? status['stage'] : '',
      };
    } on MissingPluginException {
      return _unavailableStatus;
    } on PlatformException {
      return _unavailableStatus;
    }
  }

  Future<void> download() => _invoke<void>('download');
  Future<void> importReview() => _invoke<void>('importReview');
  Future<void> cancelDownload() => _invoke<void>('cancelDownload');

  Future<void> remove() async {
    final active = _session;
    if (active != null) unawaited(close(active.token));
    await _invoke<void>('remove');
  }

  Future<void> open(String session, AssistantEvidence evidence) async {
    final active = _session;
    if (!evidence.isCurrent || active?.token == session) {
      throw _expired();
    }
    if (active != null) unawaited(close(active.token));
    final binding = _RecipeSession(session, evidence);
    _session = binding;
    binding.unsubscribe = evidence.onInvalidated(() {
      unawaited(close(session));
    });
    try {
      await _invoke<void>('open', {
        'session': session,
        'meal': evidence.meal,
        'response': evidence.response,
      });
      if (!identical(_session, binding) || !evidence.isCurrent) {
        if (_session?.token != session) await _cleanup('close', session);
        throw _expired();
      }
      binding.opened = true;
    } catch (_) {
      if (identical(_session, binding)) await close(session);
      rethrow;
    }
  }

  Future<Map<String, dynamic>> ask(String session, String question) async {
    final binding = _session;
    if (binding == null ||
        binding.token != session ||
        !binding.opened ||
        !binding.evidence.isCurrent) {
      throw _expired();
    }
    if (binding.pending != null) {
      throw StateError('A recipe question is already pending.');
    }
    final pending = Object();
    binding.pending = pending;
    try {
      final reply = await _invoke<Map<Object?, Object?>>('ask', {
        'session': session,
        'question': question,
      });
      if (!identical(_session, binding) ||
          !identical(binding.pending, pending) ||
          !binding.evidence.isCurrent) {
        throw _expired();
      }
      final text = reply?['text'];
      final citations = reply?['citations'];
      if (text is! String || text.trim().isEmpty || citations is! List) {
        throw StateError('The recipe assistant returned an invalid answer.');
      }
      final sources = binding.evidence.sources;
      return {
        'text': text,
        'citations': citations
            .whereType<String>()
            .where(sources.containsKey)
            .toSet()
            .toList(),
        if (reply?['advice'] is String) 'advice': reply!['advice'],
        if (reply?['answer_kind'] is String)
          'answer_kind': reply!['answer_kind'],
      };
    } finally {
      if (identical(binding.pending, pending)) binding.pending = null;
    }
  }

  Future<void> cancel(String session) {
    final binding = _session;
    if (binding != null && binding.token == session) {
      if (!binding.opened) return close(session);
      binding.pending = null;
    }
    return _cleanup('cancel', session);
  }

  Future<void> close(String session) {
    final binding = _session;
    if (binding != null && binding.token == session) {
      _session = null;
      binding.unsubscribe();
    }
    return _cleanup('close', session);
  }

  Future<void> _cleanup(String method, String session) async {
    try {
      await _invoke<void>(method, {'session': session});
    } on StateError {
      // The Dart scope is already revoked even if the native plugin is gone.
    }
  }

  Future<T?> _invoke<T>(
    String method, [
    Map<String, dynamic>? arguments,
  ]) async {
    if (!_isAndroid) throw StateError('The recipe assistant is unavailable.');
    try {
      return await _channel.invokeMethod<T>(method, arguments);
    } on MissingPluginException {
      throw StateError('The recipe assistant is unavailable.');
    } on PlatformException {
      throw StateError('The recipe assistant could not complete this action.');
    }
  }

  StateError _expired() =>
      StateError('The selected recipe context has expired.');
}

class _RecipeSession {
  _RecipeSession(this.token, this.evidence);

  final String token;
  final AssistantEvidence evidence;
  late final VoidCallback unsubscribe;
  bool opened = false;
  Object? pending;
}
