import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/layouts/app_scaffold.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../auth/providers/auth_provider.dart';
import '../../auth/services/auth_service.dart';

class SettingsPage extends ConsumerStatefulWidget {
  const SettingsPage({super.key});
  @override
  ConsumerState<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends ConsumerState<SettingsPage> {
  final _name = TextEditingController();
  final _form = GlobalKey<FormState>();
  bool _busy = true;
  String? _feedback;

  @override
  void initState() {
    super.initState();
    _name.text = ref.read(authProvider).customer?.name ?? '';
    WidgetsBinding.instance.addPostFrameCallback((_) async {
      if (!mounted) return;
      await _perform(() async {
        await ref.read(authProvider.notifier).loadCustomer();
        if (mounted) _name.text = ref.read(authProvider).customer?.name ?? '';
      });
    });
  }

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _perform(
    Future<void> Function() operation, {
    String? success,
  }) async {
    setState(() {
      _busy = true;
      _feedback = null;
    });
    try {
      await operation();
      if (mounted) setState(() => _feedback = success);
    } on AuthFailure catch (error) {
      if (mounted) setState(() => _feedback = error.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => _feedback = 'Could not update your account. Please retry.',
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final customer = ref.watch(authProvider).customer;
    return AppScaffold(
      currentRoute: AppRoutes.settings,
      eyebrow: 'Your private account',
      title: 'Settings.',
      subtitle: 'A little space for the details that make this yours.',
      children: [
        AppPanel(
          child: Form(
            key: _form,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  'Account information',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 18),
                TextFormField(
                  key: const ValueKey('settings_name'),
                  controller: _name,
                  enabled: !_busy,
                  maxLength: 80,
                  decoration: const InputDecoration(
                    labelText: 'Name',
                    counterText: '',
                  ),
                  validator: (value) => value == null || value.trim().isEmpty
                      ? 'Enter your name.'
                      : null,
                ),
                const SizedBox(height: 18),
                Text('Email', style: Theme.of(context).textTheme.labelLarge),
                const SizedBox(height: 6),
                SelectableText(customer?.email ?? ''),
                const SizedBox(height: 22),
                FilledButton(
                  onPressed: _busy
                      ? null
                      : () {
                          if (!_form.currentState!.validate()) return;
                          _perform(
                            () => ref
                                .read(authProvider.notifier)
                                .updateName(_name.text),
                            success: 'Your name has been updated.',
                          );
                        },
                  child: AnimatedSwitcher(
                    duration: const Duration(milliseconds: 180),
                    child: Text(
                      _busy ? 'Please wait…' : 'Save name',
                      key: ValueKey(_busy),
                    ),
                  ),
                ),
                AnimatedSize(
                  duration: const Duration(milliseconds: 180),
                  child: _feedback == null
                      ? const SizedBox.shrink()
                      : Padding(
                          padding: const EdgeInsets.only(top: 14),
                          child: Semantics(
                            liveRegion: true,
                            child: Text(_feedback!),
                          ),
                        ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 24),
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                'Account actions',
                style: Theme.of(context).textTheme.titleLarge,
              ),
              const SizedBox(height: 10),
              const Text(
                'Your pantry selections and meal results are cleared when you log out.',
              ),
              const SizedBox(height: 18),
              OutlinedButton.icon(
                onPressed: _busy
                    ? null
                    : () => _perform(ref.read(authProvider.notifier).logout),
                icon: const Icon(Icons.logout, size: 18),
                label: const Text('Log out'),
              ),
            ],
          ),
        ),
        const SizedBox(height: 22),
        OutlinedButton.icon(
          onPressed: () =>
              Navigator.pushReplacementNamed(context, AppRoutes.dashboard),
          icon: const Icon(Icons.arrow_back, size: 18),
          label: const Text('Back to Home'),
        ),
      ],
    );
  }
}
