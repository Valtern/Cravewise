import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/auth_provider.dart';
import '../services/auth_service.dart';

class FingerprintUnlockPage extends ConsumerStatefulWidget {
  const FingerprintUnlockPage({super.key});
  @override
  ConsumerState<FingerprintUnlockPage> createState() =>
      _FingerprintUnlockPageState();
}

class _FingerprintUnlockPageState extends ConsumerState<FingerprintUnlockPage> {
  bool _busy = false;
  String? _message;

  Future<void> _perform(Future<void> Function() operation) async {
    setState(() {
      _busy = true;
      _message = null;
    });
    try {
      await operation();
    } catch (error) {
      if (mounted) {
        setState(
          () => _message = error is AuthFailure
              ? error.message
              : 'Could not unlock. You can sign in with your password.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(28),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.fingerprint, size: 64),
                const SizedBox(height: 20),
                Text(
                  'Unlock CraveWise',
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const SizedBox(height: 12),
                const Text(
                  'Use your enrolled fingerprint to sign in to the account saved on this phone. CraveWise checks that your device login is still authorized.',
                ),
                const SizedBox(height: 24),
                FilledButton.icon(
                  onPressed: _busy
                      ? null
                      : () => _perform(
                          ref.read(authProvider.notifier).unlockFingerprint,
                        ),
                  icon: const Icon(Icons.fingerprint),
                  label: Text(_busy ? 'Please wait…' : 'Use fingerprint'),
                ),
                TextButton(
                  onPressed: _busy
                      ? null
                      : () => _perform(
                          ref.read(authProvider.notifier).usePassword,
                        ),
                  child: const Text('Sign in with password instead'),
                ),
                if (_message != null)
                  Semantics(liveRegion: true, child: Text(_message!)),
              ],
            ),
          ),
        ),
      ),
    ),
  );
}
