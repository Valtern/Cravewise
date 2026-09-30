import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../constraints/providers/constraints_provider.dart';
import '../../pantry/providers/pantry_provider.dart';
import '../../recommendations/providers/recommendations_provider.dart';
import '../models/customer.dart';
import '../services/auth_service.dart';

class AuthState {
  const AuthState({
    this.customer,
    this.bootstrapping = false,
    this.bootstrapError,
    this.notice,
  });
  final Customer? customer;
  final bool bootstrapping;
  final String? bootstrapError;
  final String? notice;
}

final authProvider = StateNotifierProvider<AuthController, AuthState>(
  (ref) => AuthController(ref),
);

class AuthController extends StateNotifier<AuthState> {
  AuthController(this._ref) : super(const AuthState(bootstrapping: true)) {
    bootstrap();
  }
  final Ref _ref;
  int _generation = 0;
  AuthService get _service => _ref.read(authServiceProvider);

  Future<void> bootstrap() async {
    final generation = ++_generation;
    state = const AuthState(bootstrapping: true);
    try {
      final customer = await _service.bootstrap();
      if (mounted && generation == _generation) {
        state = AuthState(customer: customer);
      }
    } on AuthFailure catch (error) {
      if (mounted && generation == _generation) {
        state = AuthState(bootstrapError: error.message);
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
    if (mounted && generation == _generation) {
      state = AuthState(customer: customer);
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
        state = AuthState(customer: customer);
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
    _generation++;
    final revoked = await _service.logout();
    _resetPrivateState();
    if (mounted) {
      state = AuthState(
        notice: revoked
            ? null
            : 'Signed out on this device. The service could not revoke the remote session while offline.',
      );
    }
  }

  void _resetPrivateState() {
    _ref.invalidate(recommendationsProvider);
    _ref.invalidate(pantryProvider);
    _ref.invalidate(constraintsProvider);
    // Generic canonical catalog data is safe to retain across accounts.
  }
}
