import 'package:dio/dio.dart';

sealed class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;

  factory ApiException.fromDioException(DioException error) {
    final response = error.response;
    final statusCode = response?.statusCode;

    if (error.type == DioExceptionType.connectionTimeout ||
        error.type == DioExceptionType.sendTimeout ||
        error.type == DioExceptionType.receiveTimeout ||
        error.type == DioExceptionType.connectionError) {
      return const ApiNetworkException(
        'Unable to reach CraveWise. Please check your internet connection.',
      );
    }

    if (statusCode != null) {
      switch (statusCode) {
        case 422:
          String? detailMsg;
          final data = response?.data;
          if (data is Map && data['detail'] is List && (data['detail'] as List).isNotEmpty) {
            final first = (data['detail'] as List).first;
            if (first is Map && first['msg'] != null) {
              detailMsg = first['msg'].toString();
            }
          }
          return ApiValidationException(
            detailMsg != null
                ? 'Invalid request: $detailMsg'
                : 'Unable to process your request. Please check your selected options.',
            statusCode: statusCode,
          );

        case 429:
          int? retryAfterSeconds;
          final retryHeader = response?.headers.value('retry-after');
          if (retryHeader != null) {
            retryAfterSeconds = int.tryParse(retryHeader.trim());
          }
          return ApiRateLimitException(
            retryAfterSeconds: retryAfterSeconds,
            statusCode: statusCode,
          );

        case 503:
          return const ApiServiceUnavailableException(
            'The CraveWise service is temporarily unavailable. Please try again shortly.',
            statusCode: 503,
          );

        default:
          if (statusCode >= 500) {
            return ApiServerException(
              'Server encountered an unexpected issue ($statusCode). Please try again later.',
              statusCode: statusCode,
            );
          }
          return ApiClientException(
            'Request failed ($statusCode). Please verify your inputs and try again.',
            statusCode: statusCode,
          );
      }
    }

    return ApiException.unknown(
      error.message ?? 'An unexpected network error occurred.',
    );
  }

  const factory ApiException.unknown(String message) = _ApiUnknownException;
}

class ApiNetworkException extends ApiException {
  const ApiNetworkException(super.message, {super.statusCode});
}

class ApiRateLimitException extends ApiException {
  const ApiRateLimitException({this.retryAfterSeconds, super.statusCode = 429})
      : super(
          retryAfterSeconds != null && retryAfterSeconds > 0
              ? 'Too many requests. Please wait $retryAfterSeconds seconds before trying again.'
              : 'Too many requests. Please wait a moment before trying again.',
        );

  final int? retryAfterSeconds;
}

class ApiServiceUnavailableException extends ApiException {
  const ApiServiceUnavailableException(super.message, {super.statusCode = 503});
}

class ApiValidationException extends ApiException {
  const ApiValidationException(super.message, {super.statusCode = 422});
}

class ApiClientException extends ApiException {
  const ApiClientException(super.message, {super.statusCode});
}

class ApiServerException extends ApiException {
  const ApiServerException(super.message, {super.statusCode});
}

class _ApiUnknownException extends ApiException {
  const _ApiUnknownException(super.message);
}
