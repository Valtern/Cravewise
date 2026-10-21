import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

final sessionStoreProvider = Provider<SessionStore>(
  (ref) => SecureSessionStore(),
);

abstract class SessionStore {
  Future<String?> read();
  Future<void> write(String refreshToken);
  Future<void> clear();
}

class FingerprintLocked implements Exception {
  const FingerprintLocked();
}

abstract class FingerprintSessionStore implements SessionStore {
  Future<bool> fingerprintSupported();
  Future<bool> fingerprintEnabled();
  Future<int?> fingerprintCustomerId();
  Future<String?> fingerprintCredentialId();
  Future<void> enableFingerprint(
    String token, {
    required int customerId,
    required String credentialId,
  });
  Future<void> replaceFingerprint(
    String token, {
    required int customerId,
    required String credentialId,
  });
  Future<void> disableFingerprint(String token);
  Future<String> unlockFingerprint();
  Future<void> lock();
}

/// Ordinary refresh tokens use secure storage. Opt-in device login uses the
/// fingerprint vault, with active access/refresh tokens kept only in memory.
class SecureSessionStore implements FingerprintSessionStore {
  static const _key = 'cravewise.refresh_token';
  static const _ownerKey = 'cravewise.fingerprint_customer';
  static const _credentialKey = 'cravewise.fingerprint_credential_id';
  final _storage = const FlutterSecureStorage();
  static const _channel = MethodChannel('com.cravewise.cravewise/fingerprint');
  String? _unlocked;
  bool get _android =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  @override
  Future<String?> read() async {
    if (await fingerprintEnabled()) {
      if (_unlocked == null) throw const FingerprintLocked();
      return _unlocked;
    }
    return _storage.read(key: _key);
  }

  @override
  Future<void> write(String refreshToken) async {
    if (await fingerprintEnabled()) {
      // Active session tokens remain in memory. The vault holds a separate
      // device credential, which must survive explicit session logout.
      _unlocked = refreshToken;
    } else {
      await _storage.write(key: _key, value: refreshToken);
    }
  }

  @override
  Future<void> clear() async {
    _unlocked = null;
    await _storage.delete(key: _key);
    if (_android) await _channel.invokeMethod<void>('clear');
    await _storage.delete(key: _ownerKey);
    await _storage.delete(key: _credentialKey);
  }

  @override
  Future<bool> fingerprintSupported() async {
    if (!_android) return false;
    try {
      return await _channel.invokeMethod<bool>('supported') == true;
    } on PlatformException {
      return false;
    } on MissingPluginException {
      return false;
    }
  }

  @override
  Future<bool> fingerprintEnabled() async {
    if (!_android) return false;
    // An unavailable vault must not silently fall back to an unprotected copy.
    final enabled = await _channel.invokeMethod<bool>('enabled') == true;
    if (enabled && await fingerprintCustomerId() == null) {
      // Discard the unreleased prototype's session-only vault safely.
      await _channel.invokeMethod<void>('clear');
      return false;
    }
    return enabled;
  }

  @override
  Future<int?> fingerprintCustomerId() async =>
      int.tryParse(await _storage.read(key: _ownerKey) ?? '');

  @override
  Future<String?> fingerprintCredentialId() =>
      _storage.read(key: _credentialKey);

  Future<void> _metadata(int customerId, String credentialId) async {
    await _storage.write(key: _ownerKey, value: '$customerId');
    await _storage.write(key: _credentialKey, value: credentialId);
    await _storage.delete(key: _key);
  }

  @override
  Future<void> enableFingerprint(
    String token, {
    required int customerId,
    required String credentialId,
  }) async {
    await _channel.invokeMethod<bool>('enable', {'token': token});
    try {
      await _metadata(customerId, credentialId);
    } catch (_) {
      await _channel.invokeMethod<void>('clear');
      rethrow;
    }
  }

  @override
  Future<void> replaceFingerprint(
    String token, {
    required int customerId,
    required String credentialId,
  }) async {
    await _channel.invokeMethod<void>('write', {'token': token});
    await _metadata(customerId, credentialId);
  }

  @override
  Future<void> disableFingerprint(String token) async {
    await _storage.write(key: _key, value: token);
    await _channel.invokeMethod<void>('clear');
    await _storage.delete(key: _ownerKey);
    await _storage.delete(key: _credentialKey);
    _unlocked = null;
  }

  @override
  Future<String> unlockFingerprint() async {
    final credential = await _channel.invokeMethod<String>('unlock');
    if (credential == null) throw const FingerprintLocked();
    return credential;
  }

  @override
  Future<void> lock() async {
    _unlocked = null;
    await _storage.delete(key: _key);
  }
}
