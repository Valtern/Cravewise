import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/network/api_exception.dart';
import '../models/customer.dart';
import 'session_store.dart';

final authServiceProvider = Provider<AuthService>(
  (ref) => AuthService(ref.watch(dioProvider), ref.watch(sessionStoreProvider)),
);

class AuthFailure implements Exception {
  const AuthFailure(this.message, {this.expired = false});
  final String message;
  final bool expired;
}

class AuthService {
  AuthService(this._dio, this._store);
  final Dio _dio;
  final SessionStore _store;
  String? _access;
  String? _refresh;
  Future<Customer>? _refreshing;
  bool _signingOut = false;
  int _generation = 0;
  Future<void> _storageOperation = Future<void>.value();

  Future<Customer?> bootstrap() async {
    final generation = _generation;
    try {
      final saved = await _store.read();
      if (generation != _generation) return null;
      _refresh = saved;
    } catch (_) {
      throw const AuthFailure(
        'Could not read your secure session. Please retry.',
      );
    }
    if (_refresh == null) return null;
    try {
      return await _rotate();
    } on AuthFailure catch (error) {
      if (!error.expired) rethrow;
      await clear();
      return null;
    }
  }

  Future<Customer> signIn({
    required String email,
    required String password,
    String? name,
  }) async {
    final generation = _generation;
    final data = await _request(
      name == null ? '/login' : '/register',
      data: {
        'email': email.trim().toLowerCase(),
        'password': password,
        if (name != null) 'name': name.trim(),
      },
    );
    return _save(data, generation);
  }

  Future<Customer> _save(Map<String, dynamic> data, int generation) async {
    final customer = Customer.fromJson(
      data['customer'] as Map<String, dynamic>,
    );
    final refresh = data['refresh_token'] as String;
    if (generation != _generation) {
      throw const AuthFailure('Session restoration was cancelled.');
    }
    try {
      await _serializeStorage(() async {
        if (generation == _generation) await _store.write(refresh);
      });
    } catch (_) {
      // Do not keep a newly issued session after persistence fails.
      try {
        await _request('/logout', data: {'refresh_token': refresh});
      } catch (_) {}
      _access = null;
      _refresh = null;
      throw const AuthFailure(
        'Could not save your session securely. Please retry.',
      );
    }
    if (generation != _generation) {
      throw const AuthFailure('Session restoration was cancelled.');
    }
    _access = data['access_token'] as String;
    _refresh = refresh;
    return customer;
  }

  Future<Customer> _rotate() {
    if (_signingOut) {
      throw const AuthFailure('Sign out is in progress.');
    }
    // Account requests share one rotation, avoiding refresh-token replay races.
    if (_refreshing != null) return _refreshing!;
    final generation = _generation;
    final pending = () async {
      if (_refresh == null) {
        throw const AuthFailure('Please sign in again.', expired: true);
      }
      final data = await _request(
        '/refresh',
        data: {'refresh_token': _refresh},
      );
      return _save(data, generation);
    }();
    _refreshing = pending;
    return pending.whenComplete(() => _refreshing = null);
  }

  Future<Customer> currentCustomer() async =>
      Customer.fromJson(await _accountRequest('GET'));

  Future<Customer> updateName(String name) async => Customer.fromJson(
    await _accountRequest('PATCH', data: {'name': name.trim()}),
  );

  Future<Map<String, dynamic>> _accountRequest(
    String method, {
    Map<String, dynamic>? data,
    String path = '/me',
  }) async {
    if (_signingOut) throw const AuthFailure('Sign out is in progress.');
    try {
      return await _request(path, method: method, data: data, authorized: true);
    } on AuthFailure catch (error) {
      if (!error.expired) rethrow;
      await _rotate();
      if (_signingOut) throw const AuthFailure('Sign out is in progress.');
      return _request(path, method: method, data: data, authorized: true);
    }
  }

  Future<Map<String, dynamic>> loadPreferences() =>
      _accountRequest('GET', path: '/preferences');

  Future<void> savePreferences(Map<String, dynamic> data) async {
    await _accountRequest('PUT', path: '/preferences', data: data);
  }

  Future<bool> logout() async {
    _signingOut = true;
    var revoked = true;
    try {
      // Finish any issued rotation before revoking its latest refresh token.
      if (_refreshing != null) {
        try {
          await _refreshing;
        } catch (_) {}
      }
      if (_refresh != null) {
        await _request('/logout', data: {'refresh_token': _refresh});
      }
    } catch (_) {
      revoked = false;
    }
    try {
      await clear();
    } finally {
      _signingOut = false;
    }
    return revoked;
  }

  Future<void> clear() async {
    _generation++;
    _access = null;
    _refresh = null;
    try {
      await _serializeStorage(_store.clear);
    } catch (_) {
      throw const AuthFailure(
        'Could not remove the saved session. Please retry logout.',
      );
    }
  }

  Future<void> _serializeStorage(Future<void> Function() operation) {
    final pending = _storageOperation.then((_) => operation());
    _storageOperation = pending.catchError((_) {});
    return pending;
  }

  Future<Map<String, dynamic>> _request(
    String path, {
    String method = 'POST',
    Map<String, dynamic>? data,
    bool authorized = false,
  }) async {
    final base = Uri.tryParse(_dio.options.baseUrl);
    if (_dio.options.baseUrl.isNotEmpty &&
        (base == null ||
            (base.scheme != 'https' &&
                !(base.scheme == 'http' &&
                    const [
                      'localhost',
                      '127.0.0.1',
                      '::1',
                    ].contains(base.host))))) {
      throw const AuthFailure(
        'Account requests require a secure HTTPS connection.',
      );
    }
    try {
      final response = await _dio.request<Map<String, dynamic>>(
        '/api/v1/auth$path',
        data: data,
        options: Options(
          method: method,
          headers: {
            if (authorized && _access != null)
              'Authorization': 'Bearer $_access',
          },
        ),
      );
      return response.data ?? {};
    } on DioException catch (error) {
      final status = error.response?.statusCode;
      if (status == 401) {
        throw AuthFailure(
          path == '/login'
              ? 'Email or password is incorrect.'
              : 'Your session has expired. Please sign in again.',
          expired: path != '/login',
        );
      }
      if (status == 409) {
        throw const AuthFailure(
          'An account with this email already exists. Please sign in.',
        );
      }
      if (path == '/preferences' && status == 404) {
        throw const AuthFailure(
          'Saved preferences are not available from the current service version yet.',
        );
      }
      if (status == 422) {
        if (path == '/preferences') {
          throw const AuthFailure(
            'Please check your pantry, budget and food restrictions.',
          );
        }
        throw const AuthFailure(
          'Please check your name, email and password. Passwords need at least 12 characters.',
        );
      }
      if (status == null && error.type == DioExceptionType.unknown) {
        throw const AuthFailure(
          'Could not complete the account request. Please retry.',
        );
      }
      throw AuthFailure(ApiException.fromDioException(error).message);
    }
  }
}
