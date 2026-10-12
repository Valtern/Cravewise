import 'package:dio/dio.dart';

import '../../../core/network/api_config.dart';
import '../../../core/network/api_exception.dart';
import '../models/pantry_ingredient.dart';

class PantryService {
  const PantryService(this._dio);

  final Dio _dio;

  Future<List<PantryIngredient>> getIngredients() async {
    try {
      final response = await _dio.get<dynamic>(ApiConfig.ingredientsEndpoint);
      final data = response.data;
      if (data is List) {
        return data
            .map(
              (item) => PantryIngredient.fromJson(item as Map<String, dynamic>),
            )
            .toList(growable: false);
      }
      throw const ApiException.unknown(
        'Unexpected ingredient catalog format received.',
      );
    } on DioException catch (e) {
      throw ApiException.fromDioException(e);
    }
  }
}
