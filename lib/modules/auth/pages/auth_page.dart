import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/grain_background.dart';
import '../providers/auth_provider.dart';
import '../services/auth_service.dart';

class AuthPage extends ConsumerStatefulWidget {
  const AuthPage({super.key, this.register = false});
  final bool register;

  @override
  ConsumerState<AuthPage> createState() => _AuthPageState();
}

class _AuthPageState extends ConsumerState<AuthPage> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  bool _obscure = true;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref
          .read(authProvider.notifier)
          .signIn(
            email: _email.text,
            password: _password.text,
            name: widget.register ? _name.text : null,
          );
    } on AuthFailure catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Could not sign in. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: GrainBackground(
      child: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(24),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  TextButton.icon(
                    onPressed: _busy
                        ? null
                        : () => Navigator.pushReplacementNamed(
                            context,
                            AppRoutes.welcome,
                          ),
                    icon: const Icon(Icons.arrow_back, size: 18),
                    label: const Text('CraveWise'),
                  ),
                  const SizedBox(height: 28),
                  Text(
                    widget.register
                        ? 'Grow your everyday menu.'
                        : 'Welcome back.',
                    style: Theme.of(context).textTheme.headlineLarge,
                  ),
                  const SizedBox(height: 10),
                  Text(
                    widget.register
                        ? 'A private account for practical meals.'
                        : 'Your next meal starts here.',
                  ),
                  const SizedBox(height: 24),
                  AppPanel(
                    child: Form(
                      key: _form,
                      child: AutofillGroup(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (widget.register) ...[
                              TextFormField(
                                key: const ValueKey('auth_name'),
                                controller: _name,
                                enabled: !_busy,
                                textCapitalization: TextCapitalization.words,
                                maxLength: 80,
                                autofillHints: const [AutofillHints.name],
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  labelText: 'Name',
                                  counterText: '',
                                ),
                                validator: (value) =>
                                    value == null || value.trim().isEmpty
                                    ? 'Enter your name.'
                                    : null,
                              ),
                              const SizedBox(height: 18),
                            ],
                            TextFormField(
                              key: const ValueKey('auth_email'),
                              controller: _email,
                              enabled: !_busy,
                              keyboardType: TextInputType.emailAddress,
                              autocorrect: false,
                              autofillHints: const [AutofillHints.email],
                              textInputAction: TextInputAction.next,
                              decoration: const InputDecoration(
                                labelText: 'Email',
                              ),
                              validator: (value) =>
                                  value == null ||
                                      !RegExp(
                                        r'^[^\s@]+@[^\s@]+\.[^\s@]+$',
                                      ).hasMatch(value.trim())
                                  ? 'Enter a valid email.'
                                  : null,
                            ),
                            const SizedBox(height: 18),
                            TextFormField(
                              key: const ValueKey('auth_password'),
                              controller: _password,
                              enabled: !_busy,
                              obscureText: _obscure,
                              autocorrect: false,
                              enableSuggestions: false,
                              maxLength: 128,
                              autofillHints: [
                                widget.register
                                    ? AutofillHints.newPassword
                                    : AutofillHints.password,
                              ],
                              decoration: InputDecoration(
                                labelText: 'Password',
                                counterText: '',
                                helperText: widget.register
                                    ? 'At least 12 characters.'
                                    : null,
                                suffixIcon: IconButton(
                                  tooltip: _obscure
                                      ? 'Show password'
                                      : 'Hide password',
                                  onPressed: () =>
                                      setState(() => _obscure = !_obscure),
                                  icon: Icon(
                                    _obscure
                                        ? Icons.visibility_outlined
                                        : Icons.visibility_off_outlined,
                                  ),
                                ),
                              ),
                              onFieldSubmitted: (_) {
                                if (!_busy) _submit();
                              },
                              validator: (value) {
                                if (value == null || value.isEmpty) {
                                  return 'Enter your password.';
                                }
                                if (widget.register && value.length < 12) {
                                  return 'Use at least 12 characters.';
                                }
                                return null;
                              },
                            ),
                            AnimatedSize(
                              duration: const Duration(milliseconds: 180),
                              child: _error == null
                                  ? const SizedBox.shrink()
                                  : Padding(
                                      padding: const EdgeInsets.only(top: 16),
                                      child: Semantics(
                                        liveRegion: true,
                                        child: Text(
                                          _error!,
                                          style: TextStyle(
                                            color: Theme.of(
                                              context,
                                            ).colorScheme.error,
                                          ),
                                        ),
                                      ),
                                    ),
                            ),
                            const SizedBox(height: 24),
                            FilledButton(
                              key: const ValueKey('auth_submit'),
                              onPressed: _busy ? null : _submit,
                              child: AnimatedSwitcher(
                                duration: const Duration(milliseconds: 180),
                                child: _busy
                                    ? const SizedBox(
                                        key: ValueKey('auth_busy'),
                                        width: 22,
                                        height: 22,
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                        ),
                                      )
                                    : Text(
                                        widget.register
                                            ? 'Create account'
                                            : 'Sign in',
                                        key: ValueKey(widget.register),
                                      ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Center(
                    child: TextButton(
                      onPressed: _busy
                          ? null
                          : () => Navigator.pushReplacementNamed(
                              context,
                              widget.register
                                  ? AppRoutes.login
                                  : AppRoutes.signup,
                            ),
                      child: Text(
                        widget.register
                            ? 'Already have an account? Sign in'
                            : 'Create a new account',
                      ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    ),
  );
}
