import 'dart:async';
import 'dart:convert';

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
    this.pageOffset = 0,
    this.visiblePage = 1,
    this.generation = 0,
    this.isLoadingMore = false,
    this.searchMode = SearchMode.ordinary,
  });

  final RecommendationStatus status;
  final RecommendationResponse? response;
  final String? errorMessage;
  final int? retryAfterSeconds;
  final DateTime? rateLimitedUntil;
  final int remainingCooldownSeconds;
  final bool isStale;
  final int pageOffset;
  final int visiblePage;
  final int generation;
  final bool isLoadingMore;
  final SearchMode searchMode;
  int get pageCount => ((response?.totalFeasible ?? 0) + 4) ~/ 5;
  List<MealRecommendation> get visibleMeals {
    final start = (visiblePage - 1) * 5 - pageOffset;
    if (response == null || start < 0) return const [];
    return response!.recommendations
        .skip(start)
        .take(5)
        .toList(growable: false);
  }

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
    int? pageOffset,
    int? visiblePage,
    int? generation,
    bool? isLoadingMore,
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
      pageOffset: pageOffset ?? this.pageOffset,
      visiblePage: visiblePage ?? this.visiblePage,
      generation: generation ?? this.generation,
      isLoadingMore: isLoadingMore ?? this.isLoadingMore,
      searchMode: searchMode,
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
  RecommendationsController(this._ref, {DateTime Function()? now})
    : _now = now ?? DateTime.now,
      super(const RecommendationsState()) {
    // Mark previous recommendations stale whenever the user changes their pantry or constraints
    _ref.listen(pantryProvider, (previous, next) {
      if (state.response != null && !setEquals(previous, next)) {
        state = state.copyWith(isStale: _responseKey != _requestKey());
      }
    });

    _ref.listen(constraintsProvider, (previous, next) {
      if (state.response != null && previous != next) {
        state = state.copyWith(isStale: _responseKey != _requestKey());
      }
    });
  }

  final Ref _ref;
  Timer? _cooldownTimer;
  final DateTime Function() _now;
  // Session-scoped LRU: at most eight bounded (100-meal) responses, never disk.
  // Expiry permits catalog changes to be picked up without cache versioning.
  final _cache =
      <String, ({RecommendationResponse response, DateTime expires})>{};
  String? _responseKey;
  int _requestId = 0;
  static const _limit = 100;

  String _requestKey() {
    final constraints = _ref.read(constraintsProvider);
    return jsonEncode([
      constraints.budget, 'TWD', constraints.recipeScope, constraints.cookNow,
      constraints.craving,
      state.searchMode.name,
      _ref.read(pantryProvider).toList()..sort(),
      const <String>[], // excluded_ingredients in this flow
      constraints.restrictions.toList()..sort(), _limit,
    ]);
  }

  void _show(
    RecommendationResponse response,
    String key,
    int offset, {
    bool pageNavigation = false,
    int page = 1,
  }) {
    if (pageNavigation) {
      // Never navigate between batches from different constraints or catalogs.
      if (state.isStale || _responseKey != key || key != _requestKey()) {
        state = state.copyWith(isLoadingMore: false);
        return;
      }
      final previous = state.response!;
      if (previous.totalFeasible != response.totalFeasible ||
          previous.catalogRevision != response.catalogRevision ||
          previous.confirmedPriceRevision != response.confirmedPriceRevision ||
          previous.appliedSearchMode != response.appliedSearchMode) {
        state = state.copyWith(
          status: RecommendationStatus.error,
          isLoadingMore: false,
          isStale: true,
          errorMessage:
              'Recipes changed. Refresh to browse the latest results.',
        );
        return;
      }
    }
    _responseKey = key;
    final stale = key != _requestKey();
    // A repeated hit on the already displayed response needs no UI rebuild.
    if (state.isSuccess &&
        identical(state.response, response) &&
        state.visiblePage == page &&
        state.isStale == stale &&
        state.errorMessage == null) {
      return;
    }
    state = state.copyWith(
      status: RecommendationStatus.success,
      response: response,
      isStale: stale,
      pageOffset: offset,
      visiblePage: page,
      generation: pageNavigation ? state.generation : state.generation + 1,
      isLoadingMore: false,
      clearError: true,
    );
  }

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    _cache.clear();
    super.dispose();
  }

  Future<void> setSearchMode(SearchMode mode) async {
    if (mode == state.searchMode) return;
    ++_requestId; // Pending work from another mode must never replace this state.
    _responseKey = null;
    state = RecommendationsState(
      searchMode: mode,
      generation: state.generation + 1,
      retryAfterSeconds: state.retryAfterSeconds,
      rateLimitedUntil: state.rateLimitedUntil,
      remainingCooldownSeconds: state.remainingCooldownSeconds,
    );
    await fetchRecommendations();
  }

  Future<void> fetchRecommendations({
    bool force = false,
    int offset = 0,
    bool pageNavigation = false,
    int page = 1,
  }) async {
    // Prevent duplicate calls if already loading
    if (state.isLoading || state.isLoadingMore) return;
    if (pageNavigation && state.isStale) return;

    final pantrySnapshot = _ref.read(pantryProvider);
    final constraints = _ref.read(constraintsProvider);
    final key = _requestKey();
    final cacheKey = '$key:$offset';
    final cached = _cache.remove(cacheKey);
    if (cached != null && _now().isBefore(cached.expires)) {
      _cache[cacheKey] = cached;
      if (!force) {
        _show(
          cached.response,
          key,
          offset,
          pageNavigation: pageNavigation,
          page: page,
        );
        return;
      }
    }

    // Cached reads do not consume the API quota; forced/unique requests obey it.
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
      status: pageNavigation
          ? RecommendationStatus.success
          : RecommendationStatus.loading,
      isLoadingMore: pageNavigation,
      clearError: true,
      clearRateLimit: true,
    );

    final service = _ref.read(recommendationsServiceProvider);
    final requestId = ++_requestId;
    final searchMode = state.searchMode;

    try {
      final response = await service.getRecommendations(
        budget: constraints.budget,
        recipeScope: constraints.recipeScope,
        cookNow: constraints.cookNow,
        craving: constraints.craving,
        searchMode: searchMode,
        availableIngredients: pantrySnapshot.toList(growable: false),
        restrictions: constraints.restrictions.toList(),
        limit: _limit,
        offset: offset,
      );

      if (!mounted || requestId != _requestId) return;
      if (force && offset == 0) {
        _cache.removeWhere((cachedKey, _) => cachedKey.startsWith('$key:'));
      }
      _cache.remove(cacheKey);
      // A warming/failed experiment must be retryable immediately, rather than
      // caching its Ordinary fallback for five minutes.
      if (searchMode != SearchMode.experimental ||
          response.experimentalStatus == 'applied' ||
          response.experimentalStatus == 'not_applicable') {
        _cache[cacheKey] = (
          response: response,
          expires: _now().add(const Duration(minutes: 5)),
        );
      }
      while (_cache.length > 8) {
        _cache.remove(_cache.keys.first);
      }
      // A late result remains labelled stale against the current inputs.
      _show(response, key, offset, pageNavigation: pageNavigation, page: page);
    } on ApiRateLimitException catch (e) {
      if (!mounted) return;
      _applyRateLimit(e, affectsRecommendations: requestId == _requestId);
    } on ApiException catch (e) {
      if (!mounted || requestId != _requestId) return;
      state = state.copyWith(
        status: RecommendationStatus.error,
        isLoadingMore: false,
        errorMessage: e.message,
      );
    } catch (_) {
      if (!mounted || requestId != _requestId) return;
      state = state.copyWith(
        status: RecommendationStatus.error,
        isLoadingMore: false,
        errorMessage: 'An unexpected error occurred while loading meals.',
      );
    }
  }

  Future<IncompleteCostPage> fetchIncompleteCosts({
    required int limit,
    required int offset,
  }) async {
    try {
      return await _ref
          .read(recommendationsServiceProvider)
          .getIncompleteCosts(
            constraints: _ref.read(constraintsProvider),
            availableIngredients: _ref
                .read(pantryProvider)
                .toList(growable: false),
            limit: limit,
            offset: offset,
          );
    } on ApiRateLimitException catch (e) {
      if (mounted) _applyRateLimit(e, browseOnly: true);
      rethrow;
    }
  }

  void _applyRateLimit(
    ApiRateLimitException error, {
    bool affectsRecommendations = false,
    bool browseOnly = false,
  }) {
    final wait = error.retryAfterSeconds ?? 60;
    _cooldownTimer?.cancel();
    state = state.copyWith(
      status: affectsRecommendations
          ? RecommendationStatus.error
          : state.status,
      isLoadingMore: affectsRecommendations ? false : state.isLoadingMore,
      errorMessage: affectsRecommendations ? error.message : state.errorMessage,
      retryAfterSeconds: wait,
      rateLimitedUntil: DateTime.now().add(Duration(seconds: wait)),
      remainingCooldownSeconds: wait > 0 ? wait : 0,
    );
    if (wait <= 0) return;
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (timer) {
      final remaining = (wait - timer.tick).clamp(0, wait);
      if (remaining == 0) {
        timer.cancel();
        _cooldownTimer = null;
      }
      state = state.copyWith(
        remainingCooldownSeconds: remaining,
        clearRateLimit: remaining == 0,
        errorMessage: browseOnly
            ? state.errorMessage
            : remaining == 0
            ? 'You can request recommendations again.'
            : 'Too many requests. Please wait $remaining seconds before trying again.',
      );
    });
  }

  Future<void> goToPage(int page) async {
    if (page < 1 ||
        page > state.pageCount ||
        state.isStale ||
        state.isLoading ||
        state.isLoadingMore) {
      return;
    }
    final offset = ((page - 1) * 5 ~/ _limit) * _limit;
    if (offset == state.pageOffset) {
      state = state.copyWith(visiblePage: page);
      return;
    }
    await fetchRecommendations(
      offset: offset,
      pageNavigation: true,
      page: page,
    );
  }
}
