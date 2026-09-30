import 'package:cravewise/core/network/api_config.dart';
import 'package:cravewise/core/network/api_exception.dart';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('ApiConfig', () {
    test('defaultBaseUrl is set to Railway development host', () {
      expect(
        ApiConfig.defaultBaseUrl,
        'https://cravewise-api-development.up.railway.app',
      );
      expect(ApiConfig.baseUrl, startsWith('http'));
      expect(ApiConfig.baseUrl.endsWith('/'), isFalse);
    });

    test('endpoint paths match backend routes', () {
      expect(ApiConfig.ingredientsEndpoint, '/api/v1/ingredients');
      expect(ApiConfig.recommendationsEndpoint, '/api/v1/recommendations');
      expect(ApiConfig.recipesEndpoint, '/api/v1/recipes');
      expect(ApiConfig.healthEndpoint, '/health');
    });
  });

  group('ApiException', () {
    test('parses 429 rate limit with Retry-After header', () {
      final dioException = DioException(
        requestOptions: RequestOptions(path: '/api/v1/recommendations'),
        response: Response(
          requestOptions: RequestOptions(path: '/api/v1/recommendations'),
          statusCode: 429,
          headers: Headers.fromMap({
            'retry-after': ['45'],
          }),
          data: {'detail': 'Too many requests'},
        ),
      );

      final exception = ApiException.fromDioException(dioException);
      expect(exception, isA<ApiRateLimitException>());
      final rateLimitEx = exception as ApiRateLimitException;
      expect(rateLimitEx.statusCode, 429);
      expect(rateLimitEx.retryAfterSeconds, 45);
      expect(rateLimitEx.message, contains('45 seconds'));
    });

    test('parses 503 service unavailable safely', () {
      final dioException = DioException(
        requestOptions: RequestOptions(path: '/api/v1/recommendations'),
        response: Response(
          requestOptions: RequestOptions(path: '/api/v1/recommendations'),
          statusCode: 503,
          data: {'detail': 'Database unavailable'},
        ),
      );

      final exception = ApiException.fromDioException(dioException);
      expect(exception, isA<ApiServiceUnavailableException>());
      expect(exception.statusCode, 503);
      expect(exception.message, contains('temporarily unavailable'));
    });

    test('parses 422 validation error message safely', () {
      final dioException = DioException(
        requestOptions: RequestOptions(path: '/api/v1/recommendations'),
        response: Response(
          requestOptions: RequestOptions(path: '/api/v1/recommendations'),
          statusCode: 422,
          data: {
            'detail': [
              {
                'loc': ['body', 'currency'],
                'msg': "Input should be 'TWD'",
                'type': 'literal_error',
              }
            ]
          },
        ),
      );

      final exception = ApiException.fromDioException(dioException);
      expect(exception, isA<ApiValidationException>());
      expect(exception.statusCode, 422);
      expect(exception.message, contains("Input should be 'TWD'"));
    });

    test('parses connection timeout as ApiNetworkException', () {
      final dioException = DioException(
        requestOptions: RequestOptions(path: '/api/v1/ingredients'),
        type: DioExceptionType.connectionTimeout,
        error: 'Connection timed out',
      );

      final exception = ApiException.fromDioException(dioException);
      expect(exception, isA<ApiNetworkException>());
      expect(exception.message, contains('internet connection'));
    });
  });
}
