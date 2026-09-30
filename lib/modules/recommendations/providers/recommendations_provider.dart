import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_exception.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../models/recommendation_response.dart';
import '../services/recommendations_service.dart';

enum RecommendationStatus {
  initial,
  loading,
  success,
  error,
}

class RecommendationsState {
  const RecommendationsState({
    this.status = RecommendationStatus.initial,
    this.response,
    this.errorMessage,
    this.retryAfterSeconds,
    this.rateLimitedUntil,
    this.isStale = false,
  });

  final RecommendationStatus status;
  final RecommendationResponse? response;
  final String? errorMessage;
  final int? retryAfterSeconds;
  final DateTime? rateLimitedUntil;
  final bool isStale;

  bool get isLoading => status == RecommendationStatus.loading;
  bool get isSuccess => status == RecommendationStatus.success;
  bool get isError => status == RecommendationStatus.error;
  bool get isInitial => status == RecommendationStatus.initial;

  bool get isRateLimited {
    if (rateLimitedUntil == null) return false;
    return DateTime.now().isBefore(rateLimitedUntil!);
  }

  int get remainingCooldownSeconds {
    if (rateLimitedUntil == null) return 0;
    final diff = rateLimitedUntil!.difference(DateTime.now()).inSeconds;
    return diff > 0 ? diff : 0;
  }

  RecommendationsState copyWith({
    RecommendationStatus? status,
    RecommendationResponse? response,
    String? errorMessage,
    int? retryAfterSeconds,
    DateTime? rateLimitedUntil,
    bool? isStale,
    bool clearError = false,
  }) {
    return RecommendationsState(
      status: status ?? this.status,
      response: response ?? this.response,
      errorMessage: clearError ? null : (errorMessage ?? this.errorMessage),
      retryAfterSeconds: retryAfterSeconds ?? this.retryAfterSeconds,
      rateLimitedUntil: rateLimitedUntil ?? this.rateLimitedUntil,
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
      if (state.isSuccess) {
        state = state.copyWith(isStale: true);
      }
    });

    _ref.listen(constraintsProvider, (previous, next) {
      if (state.isSuccess) {
        state = state.copyWith(isStale: true);
      }
    });
  }

  final Ref _ref;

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

    state = state.copyWith(
      status: RecommendationStatus.loading,
      clearError: true,
    );

    final pantryItems = _ref.read(pantryProvider).toList();
    final constraints = _ref.read(constraintsProvider);
    final service = _ref.read(recommendationsServiceProvider);

    try {
      final response = await service.getRecommendations(
        budget: constraints.budget,
        availableIngredients: pantryItems,
        restrictions: constraints.restrictions.toList(),
        limit: 20,
      );

      state = state.copyWith(
        status: RecommendationStatus.success,
        response: response,
        isStale: false,
        clearError: true,
      );
    } on ApiRateLimitException catch (e) {
      final waitSec = e.retryAfterSeconds ?? 60;
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: e.message,
        retryAfterSeconds: waitSec,
        rateLimitedUntil: DateTime.now().add(Duration(seconds: waitSec)),
      );
    } on ApiException catch (e) {
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: e.message,
      );
    } catch (_) {
      state = state.copyWith(
        status: RecommendationStatus.error,
        errorMessage: 'An unexpected error occurred while loading meals.',
      );
    }
  }
}
