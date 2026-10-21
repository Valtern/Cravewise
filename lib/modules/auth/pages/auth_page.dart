import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
import '../providers/auth_provider.dart';
import '../services/auth_service.dart';
import 'email_code_page.dart';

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

  Future<void> _fingerprint({bool forget = false}) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final controller = ref.read(authProvider.notifier);
      if (forget) {
        await controller.forgetFingerprint();
      } else {
        await controller.unlockFingerprint();
      }
    } catch (error) {
      if (mounted) {
        setState(
          () => _error = error is AuthFailure
              ? error.message
              : 'Could not unlock. Please use your password.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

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
      if (widget.register) {
        final capabilities = await ref.read(authServiceProvider).capabilities();
        if (!mounted) return;
        if (capabilities['email_available'] == true) {
          await Navigator.push<void>(
            context,
            MaterialPageRoute(
              builder: (_) => EmailCodePage(
                purpose: 'registration',
                email: _email.text.trim(),
                name: _name.text,
                password: _password.text,
              ),
            ),
          );
          return;
        }
        if (capabilities['registration_verification_required'] == true) {
          throw const AuthFailure(
            'Email delivery is temporarily unavailable. Please try again later.',
          );
        }
      }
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
    body: TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.3, end: 1),
      duration: AppMotion.duration(context, 380),
      curve: Curves.easeOutCubic,
      builder: (context, progress, child) =>
          GrainBackground(entrance: progress, child: child!),
      child: SafeArea(
        child: Align(
          alignment: Alignment.topCenter,
          child: SingleChildScrollView(
            padding: const EdgeInsets.fromLTRB(26, 54, 26, 32),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 360),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  IconButton(
                    tooltip: 'Back to welcome',
                    onPressed: _busy
                        ? null
                        : () => Navigator.pushReplacementNamed(
                            context,
                            AppRoutes.welcome,
                          ),
                    icon: const Icon(Icons.chevron_left, size: 24),
                  ),
                  const SizedBox(height: 28),
                  Text(
                    widget.register ? 'Create your account' : 'Welcome back',
                    style: Theme.of(context).textTheme.headlineLarge,
                  ),
                  const SizedBox(height: 10),
                  Text(
                    widget.register
                        ? 'Join CraveWise and start making the most of your ingredients.'
                        : 'Sign in to continue your CraveWise journey.',
                    style: Theme.of(
                      context,
                    ).textTheme.bodyLarge?.copyWith(color: AppPalette.muted),
                  ),
                  const SizedBox(height: 24),
                  if (!widget.register &&
                      ref.watch(authProvider).fingerprintAvailable) ...[
                    SizedBox(
                      width: double.infinity,
                      child: FilledButton.icon(
                        onPressed: _busy ? null : _fingerprint,
                        icon: const Icon(Icons.fingerprint),
                        label: const Text('Sign in with fingerprint'),
                      ),
                    ),
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => _fingerprint(forget: true),
                      child: const Text('Remove saved account from this phone'),
                    ),
                    const Text('Or sign in with your password'),
                    const SizedBox(height: 20),
                  ],
                  Padding(
                    padding: EdgeInsets.zero,
                    child: Form(
                      key: _form,
                      child: AutofillGroup(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (widget.register) ...[
                              const Text(
                                'Name',
                                style: TextStyle(fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 6),
                              TextFormField(
                                key: const ValueKey('auth_name'),
                                controller: _name,
                                enabled: !_busy,
                                textCapitalization: TextCapitalization.words,
                                maxLength: 80,
                                autofillHints: const [AutofillHints.name],
                                textInputAction: TextInputAction.next,
                                decoration: const InputDecoration(
                                  hintText: 'Your name',
                                  prefixIcon: Icon(
                                    Icons.person_outline,
                                    size: 19,
                                  ),
                                  counterText: '',
                                ),
                                validator: (value) =>
                                    value == null || value.trim().isEmpty
                                    ? 'Enter your name.'
                                    : null,
                              ),
                              const SizedBox(height: 22),
                            ],
                            const Text(
                              'Email',
                              style: TextStyle(fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 6),
                            TextFormField(
                              key: const ValueKey('auth_email'),
                              controller: _email,
                              enabled: !_busy,
                              keyboardType: TextInputType.emailAddress,
                              autocorrect: false,
                              autofillHints: const [AutofillHints.email],
                              textInputAction: TextInputAction.next,
                              decoration: const InputDecoration(
                                hintText: 'you@example.com',
                                prefixIcon: Icon(Icons.mail_outline, size: 19),
                              ),
                              validator: (value) =>
                                  value == null ||
                                      !RegExp(
                                        r'^[^\s@]+@[^\s@]+\.[^\s@]+$',
                                      ).hasMatch(value.trim())
                                  ? 'Enter a valid email.'
                                  : null,
                            ),
                            const SizedBox(height: 22),
                            const Text(
                              'Password',
                              style: TextStyle(fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 6),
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
                                hintText: widget.register
                                    ? 'Create a password'
                                    : 'Enter your password',
                                prefixIcon: const Icon(
                                  Icons.lock_outline,
                                  size: 19,
                                ),
                                counterText: '',
                                helperText: widget.register
                                    ? 'At least 8 characters.'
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
                                if (widget.register && value.runes.length < 8) {
                                  return 'Use at least 8 characters.';
                                }
                                if (value.runes.length > 128) {
                                  return 'Use at most 128 characters.';
                                }
                                return null;
                              },
                            ),
                            AnimatedSize(
                              duration: AppMotion.duration(context, 180),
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
                            const SizedBox(height: 30),
                            FilledButton(
                              style: FilledButton.styleFrom(
                                backgroundColor: AppPalette.olive,
                                foregroundColor: AppPalette.paper,
                              ),
                              key: const ValueKey('auth_submit'),
                              onPressed: _busy ? null : _submit,
                              child: AnimatedSwitcher(
                                duration: AppMotion.duration(context, 180),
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
                  if (!widget.register) ...[
                    TextButton(
                      onPressed: _busy
                          ? null
                          : () => openRecovery(
                              context,
                              initialEmail: _email.text,
                            ),
                      child: const Text('Forgot password?'),
                    ),
                    const Row(
                      children: [
                        Expanded(child: Divider()),
                        Padding(
                          padding: EdgeInsets.symmetric(horizontal: 16),
                          child: Text('or'),
                        ),
                        Expanded(child: Divider()),
                      ],
                    ),
                    const SizedBox(height: 16),
                    SizedBox(
                      width: double.infinity,
                      child: OutlinedButton(
                        onPressed: _busy
                            ? null
                            : () => Navigator.pushReplacementNamed(
                                context,
                                AppRoutes.signup,
                              ),
                        child: const Text('Create a new account'),
                      ),
                    ),
                  ] else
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
