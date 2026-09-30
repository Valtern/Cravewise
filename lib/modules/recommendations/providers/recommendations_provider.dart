import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_exception.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../models/recommendation_response.dart';
import '../services/recommendations_service.dart';

enum RecommendationStatus { initial, loading, success, error }

class RecommendationsState {
  const RecommendationsState({
    this.status = RecommendationStatus.initial,
    this.response,
    this.errorMessage,
    this.retryAfterSeconds,
    this.rateLimitedUntil,
    this.remainingCooldownSeconds = 0,
    this.isStale = false,
  });

  final RecommendationStatus status;
  final RecommendationResponse? response;
  final String? errorMessage;
  final int? retryAfterSeconds;
  final DateTime? rateLimitedUntil;
  final int remainingCooldownSeconds;
  final bool isStale;

  bool get isLoading => status == RecommendationStatus.loading;
  bool get isSuccess => status == RecommendationStatus.success;
  bool get isError => status == RecommendationStatus.error;
  bool get isInitial => status == RecommendationStatus.initial;

  bool get isRateLimited => remainingCooldownSeconds > 0;

  RecommendationsState copyWith({
    RecommendationStatus? status,
    RecommendationResponse? response,
    String? errorMessage,
    int? retryAfterSeconds,
    DateTime? rateLimitedUntil,
    int? remainingCooldownSeconds,
    bool? isStale,
    bool clearError = false,
    bool clearRateLimit = false,
  }) {
    return RecommendationsState(
      status: status ?? this.status,
      response: response ?? this.response,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
      retryAfterSeconds: clearRateLimit
          ? null
          : (retryAfterSeconds ?? this.retryAfterSeconds),
      rateLimitedUntil: clearRateLimit
          ? null
          : (rateLimitedUntil ?? this.rateLimitedUntil),
      remainingCooldownSeconds: clearRateLimit
          ? 0
          : (remainingCooldownSeconds ?? this.remainingCooldownSeconds),
      isStale: isStale ?? this.isStale,
    );
  }
}

final recommendationsServiceProvider = Provider<RecommendationsService>((ref) {
  return RecommendationsService(ref.watch(dioProvider));
});

final recommendationsProvider =
    StateNotifierProvider<RecommendationsController, RecommendationsState>(
      (ref) => RecommendationsController(ref),
    );

class RecommendationsController extends StateNotifier<RecommendationsState> {
  RecommendationsController(this._ref) : super(const RecommendationsState()) {
    // Mark previous recommendations stale whenever the user changes their pantry or constraints
    _ref.listen(pantryProvider, (previous, next) {
      if (state.isSuccess && !setEquals(previous, next)) {
        state = state.copyWith(isStale: true);
      }
    });

    _ref.listen(constraintsProvider, (previous, next) {
      if (state.isSuccess && previous != next) {
        state = state.copyWith(isStale: true);
      }
    });
  }

  final Ref _ref;
  Timer? _cooldownTimer;

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    super.dispose();
  }

  Future<void> fetchRecommendations({bool force = false}) async {
    // Prevent duplicate calls if already loading
    if (state.isLoading) return;

    // Respect rate limit cooldown
    if (state.isRateLimited) {
      final remaining = state.remainingCooldownSeconds;
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage:
            'Rate limit reached. Please wait $remaining seconds before requesting meals again.',
      );
      return;
    }

    _cooldownTimer?.cancel();
    _cooldownTimer = null;
    state = state.copyWith(
      status: RecommendationStatus.loading,
      clearError: true,
      clearRateLimit: true,
    );

    final pantrySnapshot = _ref.read(pantryProvider);
    final constraints = _ref.read(constraintsProvider);
    final service = _ref.read(recommendationsServiceProvider);

    try {
      final response = await service.getRecommendations(
        budget: constraints.budget,
        availableIngredients: pantrySnapshot.toList(growable: false),
        restrictions: constraints.restrictions.toList(),
        limit: 100,
      );

      if (!mounted) return;
      state = state.copyWith(
        status: RecommendationStatus.success,
        response: response,
        // These inputs are the exact snapshot sent to the backend. A late result
        // may be shown for reference, but must require an explicit refresh.
        isStale:
            !setEquals(pantrySnapshot, _ref.read(pantryProvider)) ||
            constraints != _ref.read(constraintsProvider),
        clearError: true,
      );
    } on ApiRateLimitException catch (e) {
      if (!mounted) return;
      final waitSec = e.retryAfterSeconds ?? 60;
      _cooldownTimer?.cancel();
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: e.message,
        retryAfterSeconds: waitSec,
        rateLimitedUntil: DateTime.now().add(Duration(seconds: waitSec)),
        remainingCooldownSeconds: waitSec > 0 ? waitSec : 0,
      );
      if (waitSec > 0) {
        _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
          // tick includes missed intervals if the event loop was suspended.
          final remaining = (waitSec - timer.tick).clamp(0, waitSec);
          if (remaining == 0) {
            timer.cancel();
            _cooldownTimer = null;
          }
          state = state.copyWith(
            remainingCooldownSeconds: remaining,
            clearRateLimit: remaining == 0,
            errorMessage: remaining == 0
                ? 'You can request recommendations again.'
                : 'Too many requests. Please wait $remaining seconds before trying again.',
          );
        });
      }
    } on ApiException catch (e) {
      if (!mounted) return;
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: e.message,
      );
    } catch (_) {
      if (!mounted) return;
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: 'An unexpected error occurred while loading meals.',
      );
    }
  }
}
