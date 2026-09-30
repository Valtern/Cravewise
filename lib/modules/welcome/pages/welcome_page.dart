import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/theme/app_theme.dart';
import '../../../shared/widgets/grain_background.dart';
import '../../auth/providers/auth_provider.dart';

class WelcomePage extends ConsumerWidget {
  const WelcomePage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final notice = ref.watch(authProvider).notice;
    return Scaffold(
      body: GrainBackground(
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(28),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 500),
                child: TweenAnimationBuilder<double>(
                  tween: Tween(begin: 0, end: 1),
                  duration: const Duration(milliseconds: 260),
                  builder: (context, progress, child) => Opacity(
                    opacity: progress,
                    child: Transform.translate(
                      offset: Offset(0, 8 * (1 - progress)),
                      child: child,
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'CRAVEWISE  /  EAT WELL, WASTE LESS',
                        style: Theme.of(context).textTheme.labelLarge?.copyWith(
                          color: AppPalette.olive,
                          letterSpacing: 1.5,
                        ),
                      ),
                      const SizedBox(height: 32),
                      Container(
                        width: 112,
                        height: 112,
                        decoration: BoxDecoration(
                          color: AppPalette.gold,
                          borderRadius: BorderRadius.circular(5),
                        ),
                        child: const Icon(
                          Icons.spa_outlined,
                          size: 65,
                          color: AppPalette.charcoal,
                        ),
                      ),
                      const SizedBox(height: 34),
                      Text(
                        'Good food starts with what you have.',
                        style: Theme.of(context).textTheme.displayLarge,
                      ),
                      const SizedBox(height: 20),
                      Text(
                        'Make more of your pantry. Set your budget and food needs, then explore simple meal ideas made for your day.',
                        style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                          color: AppPalette.muted,
                        ),
                      ),
                      const SizedBox(height: 24),
                      for (final benefit in [
                        'Make the most of your ingredients',
                        'Find meals within your budget',
                        'Keep everyday cooking practical',
                      ])
                        Padding(
                          padding: const EdgeInsets.only(bottom: 10),
                          child: Row(
                            children: [
                              const Icon(
                                Icons.grass_outlined,
                                size: 18,
                                color: AppPalette.olive,
                              ),
                              const SizedBox(width: 10),
                              Expanded(child: Text(benefit)),
                            ],
                          ),
                        ),
                      if (notice != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 12),
                          child: Text(notice),
                        ),
                      const SizedBox(height: 24),
                      FilledButton.icon(
                        onPressed: () => Navigator.pushReplacementNamed(
                          context,
                          AppRoutes.signup,
                        ),
                        icon: const Icon(Icons.arrow_forward),
                        label: const Text('Get started'),
                      ),
                      const SizedBox(height: 12),
                      OutlinedButton(
                        onPressed: () =>
                            Navigator.pushNamed(context, AppRoutes.login),
                        child: const Text('Sign in'),
                      ),
                      const SizedBox(height: 16),
                      Text(
                        'A little inspiration for every ingredient.',
                        style: Theme.of(context).textTheme.bodyMedium,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
