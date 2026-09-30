import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/routing/app_routes.dart';
import 'modules/auth/pages/bootstrap_page.dart';
import 'modules/auth/providers/auth_provider.dart';
import 'shared/theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: CraveWiseApp()));
}

class CraveWiseApp extends ConsumerWidget {
  const CraveWiseApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    final Widget app;
    if (auth.bootstrapping || auth.bootstrapError != null) {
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
            ? AppRoutes.welcome
            : AppRoutes.dashboard,
        onGenerateRoute: (settings) => AppRoutes.onGenerateRoute(
          settings,
          authenticated: auth.customer != null,
        ),
      );
    }
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 220),
      child: app,
    );
  }
}
