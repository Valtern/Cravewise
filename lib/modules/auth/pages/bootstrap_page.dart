import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
import '../providers/auth_provider.dart';

class BootstrapPage extends ConsumerWidget {
  const BootstrapPage({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final error = ref.watch(authProvider).bootstrapError;
    return Scaffold(
      body: GrainBackground(
        child: SafeArea(
          child: Center(
            child: Padding(
              padding: const EdgeInsets.all(28),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  const Icon(
                    Icons.spa_outlined,
                    color: AppPalette.olive,
                    size: 42,
                  ),
                  const SizedBox(height: 20),
                  Text(
                    'CRAVEWISE',
                    style: Theme.of(context).textTheme.titleLarge,
                  ),
                  const SizedBox(height: 24),
                  if (error == null) ...[
                    const CircularProgressIndicator(strokeWidth: 2),
                    const SizedBox(height: 16),
                    const Text('Restoring your session…'),
                  ] else ...[
                    Text(error, textAlign: TextAlign.center),
                    const SizedBox(height: 18),
                    FilledButton(
                      onPressed: ref.read(authProvider.notifier).bootstrap,
                      child: const Text('Retry session'),
                    ),
                    const SizedBox(height: 8),
                    OutlinedButton(
                      onPressed: ref
                          .read(authProvider.notifier)
                          .signOutOnDevice,
                      child: const Text('Sign out on this device'),
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
