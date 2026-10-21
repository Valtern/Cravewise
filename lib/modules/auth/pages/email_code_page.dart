import 'dart:async';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/auth_provider.dart';
import '../services/auth_service.dart';

String newEmailRequestId() {
  final random = Random.secure();
  final bytes = List<int>.generate(16, (_) => random.nextInt(256));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  final hex = bytes.map((v) => v.toRadixString(16).padLeft(2, '0')).join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}

class EmailCodePage extends ConsumerStatefulWidget {
  const EmailCodePage({
    super.key,
    required this.purpose,
    required this.email,
    this.name,
    this.password,
  });
  final String purpose;
  final String email;
  final String? name;
  final String? password;

  @override
  ConsumerState<EmailCodePage> createState() => _EmailCodePageState();
}

class _EmailCodePageState extends ConsumerState<EmailCodePage> {
  final _form = GlobalKey<FormState>();
  final _code = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  String _requestId = newEmailRequestId();
  String? _challengeId;
  String? _message;
  bool _busy = false;
  DateTime? _resendAt;
  Timer? _timer;

  int get _remaining => max(
    0,
    (_resendAt?.difference(DateTime.now()).inMilliseconds ?? 0) ~/ 1000,
  );

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && _resendAt != null) setState(() {});
    });
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _send();
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    _code.dispose();
    _password.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _send({bool resend = false}) async {
    if (_busy || _remaining > 0) return;
    if (resend) _requestId = newEmailRequestId();
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      final result = await ref
          .read(authServiceProvider)
          .startCode(
            purpose: widget.purpose,
            email: widget.email,
            requestId: _requestId,
            name: widget.name,
            password: widget.password,
          );
      if (!mounted) return;
      setState(() {
        _challengeId = result['challenge_id'] as String;
        _resendAt = DateTime.now().add(
          Duration(seconds: result['resend_after'] as int),
        );
        _message = result['message'] as String?;
        _code.clear();
      });
    } catch (error) {
      _failure(error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _failure(Object error) {
    if (!mounted) return;
    setState(() {
      _message = error is AuthFailure
          ? error.message
          : 'Could not complete this request. Please retry.';
      if (error is AuthFailure && error.retryAfterSeconds != null) {
        _resendAt = DateTime.now().add(
          Duration(seconds: error.retryAfterSeconds!),
        );
      }
    });
  }

  Future<void> _finish() async {
    if (_busy || _challengeId == null || !_form.currentState!.validate()) {
      return;
    }
    FocusScope.of(context).unfocus();
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      if (widget.purpose == 'registration') {
        await ref
            .read(authProvider.notifier)
            .finishRegistration(_challengeId!, _code.text);
      } else {
        await ref
            .read(authServiceProvider)
            .finishCode(
              purpose: widget.purpose,
              challengeId: _challengeId!,
              code: _code.text,
              password: widget.purpose == 'recovery' ? _password.text : null,
            );
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
            content: Text(
              widget.purpose == 'recovery'
                  ? 'Password reset. Sign in with your new password.'
                  : 'Email verified.',
            ),
          ),
        );
        Navigator.pop(context, true);
      }
    } catch (error) {
      _failure(error);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(
        widget.purpose == 'recovery' ? 'Reset password' : 'Verify email',
      ),
    ),
    body: SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(26),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Form(
              key: _form,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Icon(Icons.mark_email_read_outlined, size: 42),
                  const SizedBox(height: 18),
                  Text(
                    'Check ${widget.email}',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  const SizedBox(height: 12),
                  const Text(
                    'Enter the 8-digit code from CraveWise. It expires in 10 minutes. Check spam if needed. Each new code replaces the previous one.',
                  ),
                  const SizedBox(height: 20),
                  TextFormField(
                    key: const ValueKey('email_code'),
                    controller: _code,
                    enabled: !_busy && _challengeId != null,
                    keyboardType: TextInputType.number,
                    autofillHints: const [AutofillHints.oneTimeCode],
                    inputFormatters: [
                      FilteringTextInputFormatter.digitsOnly,
                      LengthLimitingTextInputFormatter(8),
                    ],
                    decoration: const InputDecoration(
                      labelText: 'Verification code',
                    ),
                    validator: (value) =>
                        value?.length == 8 ? null : 'Enter the 8-digit code.',
                  ),
                  if (widget.purpose == 'recovery') ...[
                    const SizedBox(height: 16),
                    TextFormField(
                      key: const ValueKey('reset_password'),
                      controller: _password,
                      enabled: !_busy,
                      obscureText: true,
                      maxLength: 128,
                      autofillHints: const [AutofillHints.newPassword],
                      decoration: const InputDecoration(
                        labelText: 'New password',
                        helperText: '8–128 characters',
                      ),
                      validator: (value) =>
                          value != null &&
                              value.runes.length >= 8 &&
                              value.runes.length <= 128
                          ? null
                          : 'Use 8–128 characters.',
                    ),
                    TextFormField(
                      controller: _confirm,
                      enabled: !_busy,
                      obscureText: true,
                      maxLength: 128,
                      decoration: const InputDecoration(
                        labelText: 'Confirm new password',
                      ),
                      validator: (value) => value == _password.text
                          ? null
                          : 'Passwords do not match.',
                    ),
                  ],
                  if (_message != null)
                    Padding(
                      padding: const EdgeInsets.symmetric(vertical: 18),
                      child: Semantics(
                        liveRegion: true,
                        child: Text(_message!),
                      ),
                    ),
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: _busy || _challengeId == null ? null : _finish,
                    child: _busy
                        ? const SizedBox(
                            width: 22,
                            height: 22,
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              semanticsLabel: 'Please wait',
                            ),
                          )
                        : Text(
                            widget.purpose == 'recovery'
                                ? 'Reset password'
                                : 'Confirm code',
                          ),
                  ),
                  TextButton(
                    onPressed: _busy || _remaining > 0
                        ? null
                        : () => _send(resend: _challengeId != null),
                    child: Text(
                      _remaining > 0
                          ? 'Resend available in ${_remaining}s'
                          : _challengeId == null
                          ? 'Retry email request'
                          : 'Send a new code',
                    ),
                  ),
                  const Text(
                    'Only request a code for an address you own. Email sending is limited to protect everyone’s access.',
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

Future<void> openRecovery(
  BuildContext context, {
  String initialEmail = '',
}) async {
  final controller = TextEditingController(text: initialEmail);
  final form = GlobalKey<FormState>();
  final email = await showDialog<String>(
    context: context,
    builder: (context) => AlertDialog(
      title: const Text('Forgot password?'),
      content: Form(
        key: form,
        child: TextFormField(
          controller: controller,
          autofocus: true,
          keyboardType: TextInputType.emailAddress,
          maxLength: 254,
          decoration: const InputDecoration(labelText: 'Your account email'),
          validator: (value) =>
              value != null &&
                  RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$').hasMatch(value.trim())
              ? null
              : 'Enter your email address.',
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () {
            if (form.currentState!.validate()) {
              Navigator.pop(context, controller.text.trim());
            }
          },
          child: const Text('Continue'),
        ),
      ],
    ),
  );
  // Dialog transitions can briefly retain the field; dispose after the route settles.
  await Future<void>.delayed(const Duration(milliseconds: 300));
  controller.dispose();
  if (email != null && context.mounted) {
    await Navigator.push(
      context,
      MaterialPageRoute<void>(
        builder: (_) => EmailCodePage(purpose: 'recovery', email: email),
      ),
    );
  }
}
