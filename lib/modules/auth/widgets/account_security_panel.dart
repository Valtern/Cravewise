import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/widgets/app_panel.dart';
import '../pages/email_code_page.dart';
import '../providers/auth_provider.dart';
import '../services/auth_service.dart';

class AccountSecurityPanel extends ConsumerStatefulWidget {
  const AccountSecurityPanel({super.key});
  @override
  ConsumerState<AccountSecurityPanel> createState() =>
      _AccountSecurityPanelState();
}

class _AccountSecurityPanelState extends ConsumerState<AccountSecurityPanel> {
  bool _busy = false;
  bool _fingerprint = false;
  bool _supported = false;
  bool _verified = false;
  bool _emailAvailable = false;
  String? _message;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _load();
    });
  }

  Future<void> _load() async {
    try {
      final service = ref.read(authServiceProvider);
      final supported = await service.fingerprintSupported();
      final enabled = await service.fingerprintEnabled();
      if (!mounted) return;
      setState(() {
        _supported = supported;
        _fingerprint = enabled;
      });
      // Local opt-in must remain visible if email delivery/status is offline.
      final capabilities = await service.capabilities();
      final status = capabilities['email_available'] == true
          ? await service.emailStatus()
          : <String, dynamic>{};
      if (mounted) {
        setState(() {
          _supported = supported;
          _fingerprint = enabled;
          _verified = status['verified'] == true;
          _emailAvailable = capabilities['email_available'] == true;
        });
      }
    } catch (_) {
      /* Password login remains available on unsupported platforms. */
    }
  }

  Future<void> _toggle(bool enabled) async {
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await ref.read(authServiceProvider).setFingerprint(enabled);
      if (mounted) setState(() => _fingerprint = enabled);
    } catch (error) {
      if (mounted) {
        setState(
          () => _message = error is AuthFailure
              ? error.message
              : 'Could not change fingerprint unlock.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 12),
    child: AppPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            'Account security',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: 12),
          if (_emailAvailable) ...[
            Text(
              _verified
                  ? 'Email verified'
                  : 'Email ownership has not been verified yet. You can keep using your existing account.',
            ),
            if (!_verified)
              TextButton.icon(
                onPressed: _busy
                    ? null
                    : () async {
                        final email = ref.read(authProvider).customer?.email;
                        if (email == null) return;
                        await Navigator.push<void>(
                          context,
                          MaterialPageRoute(
                            builder: (_) => EmailCodePage(
                              purpose: 'verification',
                              email: email,
                            ),
                          ),
                        );
                        if (mounted) _load();
                      },
                icon: const Icon(Icons.mark_email_read_outlined),
                label: const Text('Verify my email'),
              ),
          ],
          OutlinedButton.icon(
            onPressed: _busy
                ? null
                : () => Navigator.push<void>(
                    context,
                    MaterialPageRoute(
                      builder: (_) => const ChangePasswordPage(),
                    ),
                  ),
            icon: const Icon(Icons.lock_reset),
            label: const Text('Change password'),
          ),
          if (_supported || _fingerprint) ...[
            Material(
              color: Colors.transparent,
              child: SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Fingerprint quick unlock'),
                subtitle: const Text(
                  'Quickly sign in to this account on this phone, including after logout. Uses fingerprints enrolled on this phone. Password sign-in is always available.',
                ),
                value: _fingerprint,
                onChanged: _busy ? null : _toggle,
              ),
            ),
            const Text(
              'Turning this off restores ordinary secure session storage. No password is saved.',
            ),
          ],
          if (_message != null)
            Semantics(liveRegion: true, child: Text(_message!)),
        ],
      ),
    ),
  );
}

class ChangePasswordPage extends ConsumerStatefulWidget {
  const ChangePasswordPage({super.key});
  @override
  ConsumerState<ChangePasswordPage> createState() => _ChangePasswordPageState();
}

class _ChangePasswordPageState extends ConsumerState<ChangePasswordPage> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _confirm = TextEditingController();
  bool _busy = false;
  String? _message;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    _confirm.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_form.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await ref
          .read(authProvider.notifier)
          .changePassword(_current.text, _next.text);
    } catch (error) {
      if (mounted) {
        setState(
          () => _message = error is AuthFailure
              ? error.message
              : 'Could not change password. Please retry.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Change password')),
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
                  const Text(
                    'Changing your password signs out all sessions. Your saved pantry and needs stay with your account.',
                  ),
                  const SizedBox(height: 20),
                  TextFormField(
                    controller: _current,
                    obscureText: true,
                    enabled: !_busy,
                    maxLength: 128,
                    decoration: const InputDecoration(
                      labelText: 'Current password',
                    ),
                    autofillHints: const [AutofillHints.password],
                    validator: (value) => value != null && value.isNotEmpty
                        ? null
                        : 'Enter your current password.',
                  ),
                  TextFormField(
                    controller: _next,
                    obscureText: true,
                    enabled: !_busy,
                    maxLength: 128,
                    decoration: const InputDecoration(
                      labelText: 'New password',
                      helperText: '8–128 characters',
                    ),
                    autofillHints: const [AutofillHints.newPassword],
                    validator: (value) =>
                        value != null &&
                            value.runes.length >= 8 &&
                            value.runes.length <= 128
                        ? null
                        : 'Use 8–128 characters.',
                  ),
                  TextFormField(
                    controller: _confirm,
                    obscureText: true,
                    enabled: !_busy,
                    maxLength: 128,
                    decoration: const InputDecoration(
                      labelText: 'Confirm new password',
                    ),
                    validator: (value) =>
                        value == _next.text ? null : 'Passwords do not match.',
                  ),
                  if (_message != null)
                    Semantics(liveRegion: true, child: Text(_message!)),
                  const SizedBox(height: 20),
                  FilledButton(
                    onPressed: _busy ? null : _submit,
                    child: Text(
                      _busy ? 'Please wait…' : 'Change password and sign out',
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
