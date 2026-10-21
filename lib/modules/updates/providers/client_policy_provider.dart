import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../services/update_service.dart';

class ClientPolicyState {
  const ClientPolicyState({
    this.required = false,
    this.minimumBuild = 0,
    this.checking = false,
  });
  final bool required;
  final int minimumBuild;
  final bool checking;
}

final clientPolicyProvider =
    StateNotifierProvider<ClientPolicyController, ClientPolicyState>((ref) {
      final controller = ClientPolicyController(
        ref.watch(dioProvider),
        ref.watch(updateServiceProvider),
      );
      return controller;
    });

class ClientPolicyController extends StateNotifier<ClientPolicyState> {
  ClientPolicyController(this._dio, this._updates)
    : super(const ClientPolicyState()) {
    if (!_updates.supported) return;
    _interceptor = InterceptorsWrapper(
      onRequest: (options, handler) async {
        options.headers['X-CraveWise-Platform'] = 'android';
        try {
          options.headers['X-CraveWise-Build'] = await _build();
        } catch (_) {
          /* Server decides. */
        }
        handler.next(options);
      },
      onError: (error, handler) {
        if (mounted && error.response?.statusCode == 426) {
          _policyGeneration++;
          final data = error.response?.data;
          final minimum = data is Map ? data['minimum_android_build'] : null;
          state = ClientPolicyState(
            required: true,
            minimumBuild: minimum is int ? minimum : state.minimumBuild,
          );
        }
        handler.next(error);
      },
    );
    _dio.interceptors.add(_interceptor!);
    unawaited(check());
  }
  final Dio _dio;
  final UpdateService _updates;
  Interceptor? _interceptor;
  Future<int>? _installed;
  Timer? _lookupTimer;
  Completer<int>? _lookup;
  int _policyGeneration = 0;
  Future<int> _build() {
    if (_installed != null) return _installed!;
    final lookup = Completer<int>();
    _lookup = lookup;
    _installed = lookup.future;
    final timeout = Timer(const Duration(seconds: 2), () {
      if (!lookup.isCompleted) {
        lookup.completeError(TimeoutException('Build metadata unavailable'));
      }
    });
    _lookupTimer = timeout;
    _updates.installedApp().then(
      (app) {
        timeout.cancel();
        if (!lookup.isCompleted) lookup.complete(app.versionCode);
      },
      onError: (Object error, StackTrace stack) {
        timeout.cancel();
        if (!lookup.isCompleted) lookup.completeError(error, stack);
      },
    );
    return _installed!;
  }

  Future<void> check() async {
    if (!_updates.supported || state.checking) return;
    final previous = state;
    final generation = _policyGeneration;
    state = ClientPolicyState(
      required: previous.required,
      minimumBuild: previous.minimumBuild,
      checking: true,
    );
    try {
      final build = await _build();
      final response = await _dio.get<Map<String, dynamic>>(
        '/api/v1/client-policy',
      );
      final data = response.data!;
      final minimum = data['minimum_android_build'];
      if (minimum is! int ||
          minimum < 0 ||
          minimum > 2100000000 ||
          data['enforced'] is! bool) {
        throw const FormatException('Invalid client policy');
      }
      if (mounted) {
        state = ClientPolicyState(
          required: generation == _policyGeneration
              ? data['enforced'] == true && build < minimum
              : state.required,
          minimumBuild: generation == _policyGeneration
              ? minimum
              : state.minimumBuild,
        );
      }
    } catch (_) {
      // Fresh installs work offline if no lock was observed. A known server 426
      // remains a lock until a fresh policy confirms the rollback or an update.
      if (mounted) {
        state = ClientPolicyState(
          required: state.required || previous.required,
          minimumBuild: state.minimumBuild,
        );
      }
      _installed = null; // Retry transient platform errors on the next check.
    }
  }

  @override
  void dispose() {
    _lookupTimer?.cancel();
    if (_lookup != null && !_lookup!.isCompleted) {
      _lookup!.completeError(StateError('Build lookup disposed'));
    }
    if (_interceptor != null) _dio.interceptors.remove(_interceptor);
    super.dispose();
  }
}
