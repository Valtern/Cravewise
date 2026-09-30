abstract final class ApiConfig {
  static const String defaultBaseUrl =
      'https://cravewise-api-development.up.railway.app';

  /// Resolves the base URL from the compile-time environment definition
  /// (--dart-define CRAVEWISE_API_BASE_URL=...), falling back to the public
  /// Railway development API.
  static String get baseUrl {
    const fromEnv = String.fromEnvironment('CRAVEWISE_API_BASE_URL');
    final raw = fromEnv.trim().isNotEmpty ? fromEnv.trim() : defaultBaseUrl;
    return raw.endsWith('/') ? raw.substring(0, raw.length - 1) : raw;
  }

  static const Duration connectTimeout = Duration(seconds: 10);
  static const Duration receiveTimeout = Duration(seconds: 15);

  static const String ingredientsEndpoint = '/api/v1/ingredients';
  static const String recommendationsEndpoint = '/api/v1/recommendations';
  static const String recipesEndpoint = '/api/v1/recipes';
  static const String healthEndpoint = '/health';
}
