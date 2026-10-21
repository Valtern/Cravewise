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
  const AuthFailure(
    this.message, {
    this.expired = false,
    this.retryAfterSeconds,
  });
  final String message;
  final bool expired;
  final int? retryAfterSeconds;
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
  String? expiryNotice;

  Future<Customer?> bootstrap() async {
    final generation = _generation;
    try {
      final saved = await _store.read();
      if (generation != _generation) return null;
      _refresh = saved;
    } on FingerprintLocked {
      rethrow;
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
      expiryNotice = error.message;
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
    // Preserve opt-in for this account, but never transfer it to another account.
    if (_store case final FingerprintSessionStore store) {
      if (await store.fingerprintEnabled()) {
        final customer = data['customer'] as Map<String, dynamic>;
        if (await store.fingerprintCustomerId() != customer['id']) {
          await _serializeStorage(store.clear);
        } else {
          _access = data['access_token'] as String;
          final device = await _request(
            '/fingerprint/enroll',
            authorized: true,
            data: {'credential_id': await store.fingerprintCredentialId()},
          );
          await _serializeStorage(
            () => store.replaceFingerprint(
              device['device_token'] as String,
              customerId: customer['id'] as int,
              credentialId: device['credential_id'] as String,
            ),
          );
        }
      }
    }
    return _save(data, generation);
  }

  Future<Map<String, dynamic>> capabilities() async {
    try {
      return await _request('/capabilities', method: 'GET');
    } on AuthFailure {
      // Email flows themselves fail closed if unsupported; ordinary login remains.
      return {};
    }
  }

  Future<Map<String, dynamic>> startCode({
    required String purpose,
    required String email,
    required String requestId,
    String? name,
    String? password,
  }) {
    final data = {
      'email': email.trim().toLowerCase(),
      'request_id': requestId,
      if (name != null) 'name': name.trim(),
      if (password != null) 'password': password,
    };
    if (purpose == 'verification') {
      return _accountRequest('POST', path: '/verification/start', data: data);
    }
    return _request('/$purpose/start', data: data);
  }

  Future<Customer> finishRegistration(String challengeId, String code) async {
    final generation = _generation;
    final data = await _request(
      '/registration/finish',
      data: {'challenge_id': challengeId, 'code': code},
    );
    return _save(data, generation);
  }

  Future<void> finishCode({
    required String purpose,
    required String challengeId,
    required String code,
    String? password,
  }) async {
    final data = {
      'challenge_id': challengeId,
      'code': code,
      if (password != null) 'password': password,
    };
    if (purpose == 'verification') {
      await _accountRequest('POST', path: '/verification/finish', data: data);
    } else {
      await _request('/$purpose/finish', data: data);
    }
  }

  Future<Map<String, dynamic>> emailStatus() =>
      _accountRequest('GET', path: '/email-status');

  Future<void> changePassword(String current, String password) async {
    await _accountRequest(
      'POST',
      path: '/password',
      data: {'current_password': current, 'password': password},
    );
    await clear();
  }

  Future<bool> fingerprintSupported() async =>
      _store is FingerprintSessionStore &&
      await (_store).fingerprintSupported();
  Future<bool> fingerprintEnabled() async =>
      _store is FingerprintSessionStore && await (_store).fingerprintEnabled();
  Future<void> setFingerprint(bool enabled) async {
    final generation = _generation;
    if (_store is! FingerprintSessionStore || _refresh == null) {
      throw const AuthFailure(
        'Sign in with your password to set up fingerprint unlock.',
      );
    }
    final store = _store;
    Map<String, dynamic>? device;
    try {
      if (enabled) {
        final customer = await currentCustomer();
        device = await _accountRequest(
          'POST',
          path: '/fingerprint/enroll',
          data: {'credential_id': await store.fingerprintCredentialId()},
        );
        await _serializeStorage(() async {
          if (generation != _generation) throw const FingerprintLocked();
          await store.enableFingerprint(
            device!['device_token'] as String,
            customerId: customer.id,
            credentialId: device['credential_id'] as String,
          );
          await store.write(_refresh!);
        });
      } else {
        final id = await store.fingerprintCredentialId();
        if (id != null) {
          await _accountRequest(
            'POST',
            path: '/fingerprint/remove',
            data: {'credential_id': id},
          );
        }
        await _serializeStorage(() => store.disableFingerprint(_refresh!));
      }
    } catch (_) {
      if (device != null) {
        try {
          await _accountRequest(
            'POST',
            path: '/fingerprint/remove',
            data: {'credential_id': device['credential_id']},
          );
        } catch (_) {}
      }
      throw const AuthFailure(
        'Fingerprint setup could not complete. Password sign-in is available.',
      );
    }
  }

  Future<Customer> unlockFingerprint() async {
    final generation = _generation;
    if (_store is! FingerprintSessionStore) throw const FingerprintLocked();
    final String credential;
    try {
      credential = await (_store).unlockFingerprint();
    } catch (_) {
      throw const AuthFailure(
        'Fingerprint unlock did not complete. Retry or use your password.',
      );
    }
    try {
      final data = await _request(
        '/fingerprint/login',
        data: {'device_token': credential},
      );
      if (generation != _generation) {
        throw const AuthFailure('Fingerprint sign-in was cancelled.');
      }
      final owner = await (_store).fingerprintCustomerId();
      if ((data['customer'] as Map)['id'] != owner) {
        await clear();
        throw const AuthFailure(
          'Saved account could not be verified. Please use your password.',
          expired: true,
        );
      }
      return await _save(data, generation);
    } on AuthFailure catch (error) {
      if (error.expired) {
        await clear();
        throw const AuthFailure(
          'Fingerprint login has expired or was removed. Sign in with your password and enable it again.',
          expired: true,
        );
      }
      rethrow;
    }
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
      await clear(preserveFingerprint: true);
    } finally {
      _signingOut = false;
    }
    return revoked;
  }

  Future<void> clear({bool preserveFingerprint = false}) async {
    _generation++;
    _access = null;
    _refresh = null;
    try {
      await _serializeStorage(
        preserveFingerprint && _store is FingerprintSessionStore
            ? (_store).lock
            : _store.clear,
      );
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
          'Please check your details. New passwords must contain 8–128 characters; codes have 8 digits.',
        );
      }
      if (status == 429) {
        final seconds = int.tryParse(
          error.response?.headers.value('retry-after') ?? '',
        );
        throw AuthFailure(
          seconds == null
              ? 'Too many attempts. Please wait before retrying.'
              : 'Too many attempts. Try again in ${(seconds / 60).ceil()} minute(s).',
          retryAfterSeconds: seconds,
        );
      }
      if (status == 400 || status == 403 || status == 503 || status == 426) {
        final detail = error.response?.data;
        final message = detail is Map ? detail['detail'] : null;
        if (message is String && message.length <= 200) {
          throw AuthFailure(message);
        }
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
