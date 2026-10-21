import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../../recommendations/providers/recommendations_provider.dart';
import '../models/customer.dart';
import '../models/customer_preferences.dart';
import '../services/auth_service.dart';
import '../services/session_store.dart';

class AuthState {
  const AuthState({
    this.customer,
    this.bootstrapping = false,
    this.bootstrapError,
    this.notice,
    this.preferenceError,
    this.preferenceWarning,
    this.savingPreferences = false,
    this.fingerprintLocked = false,
    this.fingerprintAvailable = false,
  });
  final Customer? customer;
  final bool bootstrapping;
  final String? bootstrapError;
  final String? notice;
  final String? preferenceError;
  final String? preferenceWarning;
  final bool savingPreferences;
  final bool fingerprintLocked;
  final bool fingerprintAvailable;
}

final authProvider = StateNotifierProvider<AuthController, AuthState>(
  (ref) => AuthController(ref),
);

class AuthController extends StateNotifier<AuthState> {
  AuthController(this._ref) : super(const AuthState(bootstrapping: true)) {
    _ref.listen(pantryProvider, (_, _) => _scheduleSave());
    _ref.listen(constraintsProvider, (_, _) => _scheduleSave());
    bootstrap();
  }
  final Ref _ref;
  int _generation = 0;
  bool _preferencesReady = false;
  bool _dirty = false;
  Timer? _saveTimer;
  Future<void>? _saving;
  AuthService get _service => _ref.read(authServiceProvider);

  Future<void> bootstrap() async {
    final generation = ++_generation;
    _preferencesReady = false;
    state = const AuthState(bootstrapping: true);
    try {
      final customer = await _service.bootstrap();
      final warning = customer == null
          ? null
          : await _tryRestorePreferences(generation);
      if (mounted && generation == _generation) {
        state = AuthState(
          customer: customer,
          preferenceWarning: warning,
          notice: customer == null ? _service.expiryNotice : null,
          fingerprintAvailable:
              customer == null && await _service.fingerprintEnabled(),
        );
      }
    } on FingerprintLocked {
      if (mounted && generation == _generation) {
        state = const AuthState(
          fingerprintLocked: true,
          fingerprintAvailable: true,
        );
      }
    } on AuthFailure catch (error) {
      if (mounted && generation == _generation) {
        if (error.expired) {
          await _service.clear();
          _resetPrivateState();
          if (mounted) state = AuthState(notice: error.message);
        } else {
          state = AuthState(bootstrapError: error.message);
        }
      }
    } catch (_) {
      if (mounted && generation == _generation) {
        state = const AuthState(
          bootstrapError: 'Could not restore your session. Please retry.',
        );
      }
    }
  }

  Future<void> signIn({
    required String email,
    required String password,
    String? name,
  }) async {
    final generation = ++_generation;
    final customer = await _service.signIn(
      email: email,
      password: password,
      name: name,
    );
    await _signedIn(customer, generation);
  }

  Future<void> finishRegistration(String challengeId, String code) async {
    final generation = ++_generation;
    final customer = await _service.finishRegistration(challengeId, code);
    await _signedIn(customer, generation);
  }

  Future<void> unlockFingerprint() async {
    final generation = ++_generation;
    try {
      final customer = await _service.unlockFingerprint();
      await _signedIn(customer, generation);
    } on AuthFailure catch (error) {
      if (error.expired && mounted && generation == _generation) {
        _resetPrivateState();
        state = AuthState(notice: error.message);
      }
      rethrow;
    }
  }

  Future<void> usePassword() async {
    ++_generation;
    await _service.clear(preserveFingerprint: true);
    _resetPrivateState();
    if (mounted) {
      state = AuthState(
        fingerprintAvailable: await _service.fingerprintEnabled(),
        notice: 'Sign in with your password or use fingerprint quick login.',
      );
    }
  }

  Future<void> forgetFingerprint() async {
    ++_generation;
    await _service.clear();
    _resetPrivateState();
    if (mounted) {
      state = const AuthState(
        notice: 'Saved fingerprint login removed from this phone.',
      );
    }
  }

  Future<void> changePassword(String current, String password) async {
    await _service.changePassword(current, password);
    ++_generation;
    _resetPrivateState();
    if (mounted) {
      state = const AuthState(
        notice:
            'Password changed. Please sign in again. Other sessions were signed out.',
      );
    }
  }

  Future<void> _signedIn(Customer customer, int generation) async {
    if (mounted && generation == _generation) {
      _resetPrivateState();
      state = const AuthState(bootstrapping: true);
      try {
        final warning = await _tryRestorePreferences(generation);
        if (mounted && generation == _generation) {
          state = AuthState(customer: customer, preferenceWarning: warning);
        }
      } on AuthFailure catch (error) {
        if (mounted && generation == _generation) {
          await _service.clear();
          _resetPrivateState();
          if (mounted) state = AuthState(notice: error.message);
        }
      }
    }
  }

  Future<String?> _tryRestorePreferences(int generation) async {
    try {
      await _restorePreferences(generation);
      return null;
    } on AuthFailure catch (error) {
      if (error.expired) rethrow;
      return '${error.message} Reload saved setup to enable account saving.';
    } catch (_) {
      return 'Saved preferences could not be loaded. Reload saved setup to enable account saving.';
    }
  }

  Future<void> reloadPreferences() async {
    if (state.customer == null || _preferencesReady) return;
    final generation = _generation;
    try {
      final warning = await _tryRestorePreferences(generation);
      if (mounted && generation == _generation) {
        state = AuthState(customer: state.customer, preferenceWarning: warning);
      }
    } on AuthFailure catch (error) {
      if (mounted && generation == _generation && error.expired) {
        _generation++;
        await _service.clear();
        _resetPrivateState();
        if (mounted) state = AuthState(notice: error.message);
      }
    }
  }

  Future<void> _restorePreferences(int generation) async {
    final data = await _service.loadPreferences();
    final catalog = await _ref.read(pantryCatalogProvider.future);
    final preferences = CustomerPreferences.fromJson(
      data,
      catalog.map((e) => e.name).toSet(),
    );
    if (!mounted || generation != _generation) return;
    _ref.read(pantryProvider.notifier).restore(preferences.pantry);
    _ref.read(constraintsProvider.notifier).restore(preferences.constraints);
    _dirty = false;
    _preferencesReady = true;
  }

  void _scheduleSave() {
    if (!_preferencesReady || state.customer == null) return;
    _dirty = true;
    _saveTimer?.cancel();
    state = AuthState(customer: state.customer, savingPreferences: true);
    _saveTimer = Timer(
      const Duration(milliseconds: 700),
      () => flushPreferences(),
    );
  }

  Future<void> flushPreferences() async {
    _saveTimer?.cancel();
    if (_saving != null) return _saving;
    if (!_preferencesReady || !_dirty) return;
    final generation = _generation;
    final pending = () async {
      try {
        // Serialize writes; changes during an in-flight request become one latest snapshot.
        while (mounted && generation == _generation && _dirty) {
          _dirty = false;
          final data = CustomerPreferences(
            pantry: _ref.read(pantryProvider),
            constraints: _ref.read(constraintsProvider),
          );
          await _service.savePreferences(data.toJson());
        }
        if (mounted && generation == _generation) {
          state = AuthState(customer: state.customer);
        }
      } on AuthFailure catch (error) {
        if (mounted && generation == _generation && error.expired) {
          _generation++;
          await _service.clear();
          _resetPrivateState();
          if (mounted) state = AuthState(notice: error.message);
        } else {
          _saveFailed(generation);
        }
      } catch (_) {
        _saveFailed(generation);
      }
    }();
    _saving = pending;
    await pending;
    _saving = null;
  }

  void _saveFailed(int generation) {
    if (mounted && generation == _generation) {
      _dirty = true;
      state = AuthState(
        customer: state.customer,
        preferenceError:
            'Preferences could not be saved. Retry before closing the app.',
      );
    }
  }

  Future<void> loadCustomer() async => _update(_service.currentCustomer());
  Future<void> updateName(String name) async =>
      _update(_service.updateName(name));

  Future<void> _update(Future<Customer> operation) async {
    final generation = _generation;
    try {
      final customer = await operation;
      if (mounted && generation == _generation) {
        state = AuthState(
          customer: customer,
          preferenceWarning: state.preferenceWarning,
          preferenceError: state.preferenceError,
          savingPreferences: state.savingPreferences,
        );
      }
    } on AuthFailure catch (error) {
      if (error.expired && generation == _generation) {
        _generation++;
        await _service.clear();
        _resetPrivateState();
        if (mounted) state = AuthState(notice: error.message);
      }
      rethrow;
    }
  }

  Future<void> logout() async {
    await flushPreferences();
    final unsaved = _dirty;
    _preferencesReady = false;
    _generation++;
    final revoked = await _service.logout();
    _resetPrivateState();
    if (mounted) {
      state = AuthState(
        fingerprintAvailable: await _service.fingerprintEnabled(),
        notice: revoked
            ? (unsaved
                  ? 'Signed out. Recent preference changes could not be saved; your last saved setup is retained.'
                  : null)
            : 'Signed out on this device. The service could not revoke the remote session while offline.',
      );
    }
  }

  Future<void> signOutOnDevice() async {
    // Invalidate late bootstrap/restore responses before leaving the error screen.
    _generation++;
    _resetPrivateState();
    try {
      await _service.clear();
      if (mounted) state = const AuthState();
    } on AuthFailure catch (error) {
      if (mounted) state = AuthState(bootstrapError: error.message);
    }
  }

  void _resetPrivateState() {
    _saveTimer?.cancel();
    _preferencesReady = false;
    _dirty = false;
    _ref.invalidate(recommendationsProvider);
    _ref.invalidate(pantryProvider);
    _ref.invalidate(constraintsProvider);
    // Generic canonical catalog data is safe to retain across accounts.
  }

  @override
  void dispose() {
    _saveTimer?.cancel();
    super.dispose();
  }
}
