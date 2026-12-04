import 'package:dio/dio.dart';

import '../../../core/network/api_config.dart';
import '../../../core/network/api_exception.dart';
import '../../constraints/models/meal_constraints.dart';
import '../models/recommendation_response.dart';

class RecommendationsService {
  const RecommendationsService(this._dio);

  final Dio _dio;

  Future<IncompleteCostPage> getIncompleteCosts({
    required MealConstraints constraints,
    required List<String> availableIngredients,
    List<String> excludedIngredients = const [],
    required int limit,
    required int offset,
  }) async {
    final payload = Map<String, dynamic>.unmodifiable({
      'budget': constraints.budget,
      'recipe_scope': constraints.recipeScope,
      'cook_now': constraints.cookNow,
      'craving': constraints.craving,
      'available_ingredients': List<String>.unmodifiable(availableIngredients),
      'excluded_ingredients': List<String>.unmodifiable(excludedIngredients),
      'restrictions': List<String>.unmodifiable(constraints.restrictions),
      'limit': limit,
      'offset': offset,
    });
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        '${ApiConfig.recommendationsEndpoint}/incomplete-costs',
        data: payload,
      );
      return IncompleteCostPage.fromJson(
        response.data!,
        appliedRequest: payload,
      );
    } on DioException catch (e) {
      throw ApiException.fromDioException(e);
    }
  }

  Future<RecommendationResponse> getRecommendations({
    required int? budget,
    required List<String> availableIngredients,
    List<String> excludedIngredients = const [],
    List<String> restrictions = const [],
    int limit = 100,
    int offset = 0,
    String recipeScope = 'meals',
    bool cookNow = false,
    String craving = '',
    SearchMode searchMode = SearchMode.ordinary,
  }) async {
    var payload = Map<String, dynamic>.unmodifiable({
      'budget': budget,
      'recipe_scope': recipeScope,
      'cook_now': cookNow,
      'craving': craving,
      'currency': 'TWD',
      'available_ingredients': List<String>.unmodifiable(availableIngredients),
      'excluded_ingredients': List<String>.unmodifiable(excludedIngredients),
      'restrictions': List<String>.unmodifiable(restrictions),
      'limit': limit,
      'offset': offset,
      // Omission preserves compatibility with an older backend during rollout.
      if (searchMode == SearchMode.experimental) 'search_mode': searchMode.name,
    });
    try {
      Response<dynamic> response;
      var oldServerFallback = false;
      try {
        response = await _dio.post<dynamic>(
          ApiConfig.recommendationsEndpoint,
          data: payload,
        );
      } on DioException catch (e) {
        final data = e.response?.data;
        final errors = data is Map ? data['detail'] : null;
        final unsupported =
            searchMode == SearchMode.experimental &&
            e.response?.statusCode == 422 &&
            errors is List &&
            errors.isNotEmpty &&
            errors.every(
              (item) =>
                  item is Map &&
                  item['type'] == 'extra_forbidden' &&
                  item['loc'] is List &&
                  (item['loc'] as List).join('.') == 'body.search_mode',
            );
        if (!unsupported) rethrow;
        oldServerFallback = true;
        payload = Map<String, dynamic>.unmodifiable(
          Map<String, dynamic>.of(payload)..remove('search_mode'),
        );
        response = await _dio.post<dynamic>(
          ApiConfig.recommendationsEndpoint,
          data: payload,
        );
      }

      final data = response.data;
      if (data is Map<String, dynamic>) {
        return RecommendationResponse.fromJson({
          ...data,
          if (oldServerFallback) ...{
            'requested_search_mode': 'experimental',
            'applied_search_mode': 'ordinary',
            'experimental_status': 'fallback',
            'experimental_fallback_reason': 'server_unsupported',
          },
        }, appliedRequest: payload);
      }
      throw const ApiException.unknown(
        'Unexpected recommendation response format received.',
      );
    } on DioException catch (e) {
      throw ApiException.fromDioException(e);
    }
  }
}
