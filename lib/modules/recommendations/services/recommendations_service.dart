import 'package:dio/dio.dart';

import '../../../core/network/api_config.dart';
import '../../../core/network/api_exception.dart';
import '../models/recommendation_response.dart';

class RecommendationsService {
  const RecommendationsService(this._dio);

  final Dio _dio;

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
  }) async {
    try {
      final response = await _dio.post<dynamic>(
        ApiConfig.recommendationsEndpoint,
        data: {
          'budget': budget,
          'recipe_scope': recipeScope,
          'cook_now': cookNow,
          'craving': craving,
          'currency': 'TWD',
          'available_ingredients': availableIngredients,
          'excluded_ingredients': excludedIngredients,
          'restrictions': restrictions,
          'limit': limit,
          'offset': offset,
        },
      );

      final data = response.data;
      if (data is Map<String, dynamic>) {
        return RecommendationResponse.fromJson(data);
      }
      throw const ApiException.unknown(
        'Unexpected recommendation response format received.',
      );
    } on DioException catch (e) {
      throw ApiException.fromDioException(e);
    }
  }
}
