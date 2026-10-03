import 'package:flutter/material.dart';
import '../../../shared/theme/app_motion.dart';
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
    return GrainBackground(
      child: Scaffold(
        backgroundColor: Colors.transparent,
        body: SafeArea(
          child: Align(
            alignment: const Alignment(0, -0.25),
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 34, vertical: 32),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 330),
                child: TweenAnimationBuilder<double>(
                  tween: Tween(begin: 0, end: 1),
                  duration: AppMotion.duration(context, 260),
                  builder: (context, progress, child) => Opacity(
                    opacity: progress,
                    child: Transform.translate(
                      offset: Offset(0, 8 * (1 - progress)),
                      child: child,
                    ),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Icon(Icons.spa, size: 48, color: AppPalette.olive),
                      const SizedBox(height: 16),
                      const Text(
                        'CRAVEWISE',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 28,
                          letterSpacing: 3,
                          fontWeight: FontWeight.w700,
                          color: AppPalette.olive,
                        ),
                      ),
                      const SizedBox(height: 8),
                      const Text(
                        'Good Food\nStarts with What You Have',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 17,
                          height: 1.2,
                          fontWeight: FontWeight.w600,
                        ),
                      ),
                      const SizedBox(height: 18),
                      const Text(
                        'Turn your ingredients into delicious meals. Save money, waste less, and eat better.',
                        textAlign: TextAlign.center,
                        style: TextStyle(
                          fontSize: 13,
                          height: 1.45,
                          color: AppPalette.muted,
                        ),
                      ),
                      const SizedBox(height: 26),
                      const _Benefit(
                        Icons.restaurant,
                        'Make the most\nof your ingredients',
                      ),
                      const _Benefit(
                        Icons.eco,
                        'Discover affordable\nmeal options',
                      ),
                      const _Benefit(
                        Icons.rice_bowl,
                        'Simple, practical meals\nfor everyday life',
                      ),
                      if (notice != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 10),
                          child: Text(notice),
                        ),
                      const SizedBox(height: 20),
                      FilledButton(
                        onPressed: () => Navigator.pushReplacementNamed(
                          context,
                          AppRoutes.signup,
                        ),
                        child: const Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text('Get started'),
                            SizedBox(width: 16),
                            Icon(Icons.arrow_forward, size: 18),
                          ],
                        ),
                      ),
                      const SizedBox(height: 8),
                      OutlinedButton(
                        onPressed: () =>
                            Navigator.pushNamed(context, AppRoutes.login),
                        child: const Text('Sign in'),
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

class _Benefit extends StatelessWidget {
  const _Benefit(this.icon, this.text);
  final IconData icon;
  final String text;
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: 14),
    child: Row(
      children: [
        Container(
          width: 42,
          height: 42,
          decoration: const BoxDecoration(
            color: Color(0xFFEED398),
            shape: BoxShape.circle,
          ),
          child: Icon(icon, size: 24, color: AppPalette.olive),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: Text(text, style: const TextStyle(fontSize: 13, height: 1.4)),
        ),
      ],
    ),
  );
}
