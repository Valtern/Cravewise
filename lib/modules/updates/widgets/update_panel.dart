import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/theme/app_theme.dart';
import '../providers/update_provider.dart';

class UpdatePanel extends ConsumerWidget {
  const UpdatePanel({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final state = ref.watch(updateProvider);
    final controller = ref.read(updateProvider.notifier);
    if (!controller.supported) return const SizedBox.shrink();
    final busy =
        state.phase == UpdatePhase.checking ||
        state.phase == UpdatePhase.downloading;
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: AppPanel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('App updates', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 8),
            Text(
              'CraveWise${state.installed == null ? '' : ' · Version ${state.installed!.version}'}',
            ),
            if (state.available) ...[
              const SizedBox(height: 10),
              Text(
                'Update available · Version ${state.release!.version}',
                style: const TextStyle(
                  fontWeight: FontWeight.w600,
                  color: AppPalette.olive,
                ),
              ),
              for (final note in state.release!.releaseNotes) Text('• $note'),
            ] else if (state.phase == UpdatePhase.current)
              const Text('You’re up to date.'),
            if (state.phase == UpdatePhase.downloading) ...[
              const SizedBox(height: 12),
              TweenAnimationBuilder<double>(
                tween: Tween(end: state.progress ?? 0),
                duration: AppMotion.duration(context, 180),
                builder: (_, value, _) => LinearProgressIndicator(
                  value: state.progress == null ? null : value,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                state.progress == null
                    ? 'Downloading update…'
                    : 'Downloading update · ${(state.progress! * 100).round()}%',
              ),
            ],
            if (state.message != null) ...[
              const SizedBox(height: 10),
              Text(state.message!),
            ],
            const SizedBox(height: 12),
            if (state.available) ...[
              FilledButton.icon(
                onPressed: busy ? null : controller.downloadAndInstall,
                icon: const Icon(Icons.system_update_alt, size: 18),
                label: Text(
                  state.phase == UpdatePhase.ready
                      ? 'Install downloaded update'
                      : 'Download and install update',
                ),
              ),
              const SizedBox(height: 8),
            ],
            OutlinedButton(
              onPressed: busy ? null : () => controller.check(manual: true),
              child: Text(
                state.phase == UpdatePhase.checking
                    ? 'Checking…'
                    : 'Check for updates',
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Android asks you to confirm installation. Your CraveWise data is kept when updating a signed release.',
              style: TextStyle(fontSize: 11),
            ),
          ],
        ),
      ),
    );
  }
}
