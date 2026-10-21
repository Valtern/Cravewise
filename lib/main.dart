import 'package:flutter/material.dart';
import 'shared/theme/app_motion.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/routing/app_routes.dart';
import 'modules/auth/pages/bootstrap_page.dart';
import 'modules/auth/pages/fingerprint_unlock_page.dart';
import 'modules/auth/providers/auth_provider.dart';
import 'modules/updates/providers/update_provider.dart';
import 'modules/updates/providers/client_policy_provider.dart';
import 'modules/updates/widgets/mandatory_update_page.dart';
import 'shared/theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: CraveWiseApp()));
}

class CraveWiseApp extends ConsumerStatefulWidget {
  const CraveWiseApp({super.key});

  @override
  ConsumerState<CraveWiseApp> createState() => _CraveWiseAppState();
}

class _CraveWiseAppState extends ConsumerState<CraveWiseApp>
    with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAccessibilityFeatures() => setState(() {});

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      ref.read(clientPolicyProvider.notifier).check();
    }
    if (state == AppLifecycleState.inactive ||
        state == AppLifecycleState.paused) {
      ref.read(authProvider.notifier).flushPreferences();
    }
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(clientPolicyProvider, (previous, next) {
      if (previous?.required == true && !next.required) {
        final account = ref.read(authProvider);
        if (account.customer == null && account.bootstrapError != null) {
          ref.read(authProvider.notifier).bootstrap();
        }
      }
    });
    ref.watch(updateProvider);
    final policy = ref.watch(clientPolicyProvider);
    final auth = ref.watch(authProvider);
    final Widget app;
    if (policy.required) {
      app = MaterialApp(
        key: const ValueKey('mandatory_update'),
        title: 'CraveWise',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light,
        home: const MandatoryUpdatePage(),
      );
    } else if (auth.fingerprintLocked) {
      app = MaterialApp(
        key: const ValueKey('fingerprint_locked'),
        title: 'CraveWise',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light,
        home: const FingerprintUnlockPage(),
      );
    } else if (auth.bootstrapping || auth.bootstrapError != null) {
      app = MaterialApp(
        key: const ValueKey('bootstrap'),
        title: 'CraveWise',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light,
        home: const BootstrapPage(),
      );
    } else {
      app = MaterialApp(
        key: ValueKey(auth.customer?.id ?? 'signed_out'),
        title: 'CraveWise',
        debugShowCheckedModeBanner: false,
        theme: AppTheme.light,
        initialRoute: auth.customer == null
            ? (auth.fingerprintAvailable ? AppRoutes.login : AppRoutes.welcome)
            : AppRoutes.dashboard,
        onGenerateRoute: (settings) => AppRoutes.onGenerateRoute(
          settings,
          authenticated: auth.customer != null,
        ),
      );
    }
    // Auth swaps briefly mount two apps; their focus scopes need a common
    // Directionality for reading-order traversal during the transition.
    return Directionality(
      textDirection: TextDirection.ltr,
      child: AnimatedSwitcher(
        duration: AppMotion.duration(context, 220),
        transitionBuilder: (child, animation) => FadeTransition(
          opacity: animation.drive(
            CurveTween(
              curve: child.key == app.key
                  ? const Interval(0.3, 1, curve: Curves.easeOutCubic)
                  : const Interval(0.7, 1, curve: Curves.easeOutCubic),
            ),
          ),
          child: child,
        ),
        child: app,
      ),
    );
  }
}
