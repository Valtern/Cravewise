import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/client_policy_provider.dart';
import 'update_panel.dart';

class MandatoryUpdatePage extends ConsumerWidget {
  const MandatoryUpdatePage({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) => Scaffold(
    body: SafeArea(
      child: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(26),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 480),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Icon(Icons.system_update, size: 52),
                const SizedBox(height: 20),
                Text(
                  'Update CraveWise to continue',
                  style: Theme.of(context).textTheme.headlineMedium,
                ),
                const SizedBox(height: 12),
                const Text(
                  'This app version is no longer supported for account access. Install the latest signed update. Your saved pantry and account data are kept.',
                ),
                const SizedBox(height: 20),
                const UpdatePanel(),
                OutlinedButton(
                  onPressed: ref.watch(clientPolicyProvider).checking
                      ? null
                      : () => ref.read(clientPolicyProvider.notifier).check(),
                  child: const Text('Retry access check'),
                ),
              ],
            ),
          ),
        ),
      ),
    ),
  );
}
