import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:cravewise/modules/auth/services/session_store.dart';

class MemorySessionStore implements SessionStore {
  MemorySessionStore([this.token]);
  String? token;
  @override
  Future<String?> read() async => token;
  @override
  Future<void> write(String refreshToken) async {
    token = refreshToken;
  }

  @override
  Future<void> clear() async {
    token = null;
  }
}

const mockCustomer = {'id': 1, 'name': 'Alex', 'email': 'alex@example.com'};
const mockSession = {
  'access_token': 'test-access',
  'refresh_token': 'test-refresh',
  'token_type': 'bearer',
  'expires_in': 900,
  'customer': mockCustomer,
};

class MockHttpClientAdapter implements HttpClientAdapter {
  MockHttpClientAdapter(this.handler);

  MockHttpClientAdapter.withPreferences(
    Future<ResponseBody> Function(RequestOptions) handler, {
    bool mockCatalog = true,
  }) : handler = ((options) async {
         if (options.path.endsWith('/auth/capabilities')) {
           return jsonResponse({
             'email_available': false,
             'registration_verification_required': false,
             'password_minimum': 8,
           });
         }
         if (options.path.endsWith('/auth/preferences')) {
           return Future.value(
             jsonResponse(
               options.method == 'PUT'
                   ? options.data
                   : {'pantry': [], 'budget': 100, 'restrictions': []},
             ),
           );
         }
         if (mockCatalog && options.path.endsWith('/ingredients')) {
           return Future.value(jsonResponse(mockIngredientsJson));
         }
         return handler(options);
       });

  final Future<ResponseBody> Function(RequestOptions options) handler;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) {
    return handler(options);
  }

  @override
  void close({bool force = false}) {}

  static ResponseBody jsonResponse(
    dynamic data, {
    int statusCode = 200,
    Map<String, List<String>>? headers,
  }) {
    final responseHeaders = {
      Headers.contentTypeHeader: [Headers.jsonContentType],
      ...?headers,
    };
    final jsonString = jsonEncode(data);
    return ResponseBody.fromString(
      jsonString,
      statusCode,
      headers: responseHeaders,
    );
  }
}

const mockIngredientsJson = [
  {'id': 1, 'name': 'apple'},
  {'id': 28, 'name': 'egg'},
  {'id': 43, 'name': 'onion'},
  {'id': 56, 'name': 'rice'},
  {'id': 64, 'name': 'spinach'},
  {'id': 69, 'name': 'tomato'},
];

const mockRecommendationResponseJson = {
  'currency': 'TWD',
  'total_feasible': 1,
  'recommendations': [
    {
      'id': 70,
      'name': 'Rice egg congee',
      'description':
          'A synthetic two-serving meal combining rice, egg, ginger.',
      'prep_minutes': 35,
      'servings': 2,
      'cuisine': 'Chinese inspired',
      'tags': ['breakfast', 'contains-egg', 'vegetarian'],
      'covered_ingredients': [
        {'name': 'egg', 'quantity': '3.000', 'unit': 'piece'},
        {'name': 'rice', 'quantity': '100.000', 'unit': 'g'},
      ],
      'missing_ingredients': [
        {
          'name': 'ginger',
          'quantity': '10.000',
          'unit': 'g',
          'estimated_cost': '1.40',
        },
        {
          'name': 'salt',
          'quantity': '2.000',
          'unit': 'g',
          'estimated_cost': '0.04',
        },
      ],
      'estimated_additional_cost': '1.44',
    },
  ],
};
