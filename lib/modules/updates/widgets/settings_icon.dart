import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../../shared/theme/app_theme.dart';
import '../providers/update_provider.dart';

class SettingsIcon extends ConsumerWidget {
  const SettingsIcon({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final available = ref.watch(
      updateProvider.select((value) => value.available),
    );
    return Stack(
      clipBehavior: Clip.none,
      children: [
        const Icon(Icons.settings_outlined, color: AppPalette.olive),
        Positioned(
          right: -5,
          top: -5,
          child: AnimatedSwitcher(
            duration: AppMotion.duration(context, 180),
            child: available
                ? Semantics(
                    label: 'Update available',
                    child: Container(
                      key: const ValueKey('settings_update_badge'),
                      width: 15,
                      height: 15,
                      alignment: Alignment.center,
                      decoration: const BoxDecoration(
                        color: AppPalette.gold,
                        shape: BoxShape.circle,
                      ),
                      child: const Text(
                        '!',
                        style: TextStyle(
                          fontSize: 11,
                          height: 1,
                          fontWeight: FontWeight.bold,
                          color: AppPalette.charcoal,
                        ),
                      ),
                    ),
                  )
                : const SizedBox.shrink(),
          ),
        ),
      ],
    );
  }
}
