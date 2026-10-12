import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../providers/recommendations_provider.dart';

class CravingInput extends ConsumerStatefulWidget {
  const CravingInput({super.key});

  @override
  ConsumerState<CravingInput> createState() => _CravingInputState();
}

class _CravingInputState extends ConsumerState<CravingInput> {
  late final TextEditingController _text;

  @override
  void initState() {
    super.initState();
    _text = TextEditingController(text: ref.read(constraintsProvider).craving);
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  void _apply() {
    ref.read(constraintsProvider.notifier).setCraving(_text.text);
    FocusScope.of(context).unfocus();
    ref.read(recommendationsProvider.notifier).fetchRecommendations();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(recommendationsProvider);
    final busy = state.isLoading || state.isLoadingMore || state.isRateLimited;
    return AppPanel(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            'What are you craving?',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          TextField(
            key: const ValueKey('craving_input'),
            controller: _text,
            maxLength: 300,
            minLines: 1,
            maxLines: 3,
            textInputAction: TextInputAction.search,
            inputFormatters: [LengthLimitingTextInputFormatter(300)],
            decoration: const InputDecoration(
              hintText: 'Warm, creamy and comforting…',
              labelText: 'Your craving (optional)',
              alignLabelWithHint: true,
            ),
            onSubmitted: busy ? null : (_) => _apply(),
          ),
          const Text(
            'Cravings guide the order. Your pantry, budget and selected restrictions still apply.',
          ),
          Wrap(
            spacing: 8,
            children: [
              FilledButton(
                onPressed: busy ? null : _apply,
                child: const Text('Find my craving'),
              ),
              TextButton(
                onPressed: busy
                    ? null
                    : () {
                        _text.clear();
                        _apply();
                      },
                child: const Text('Browse normally'),
              ),
              TextButton(
                onPressed: () =>
                    Navigator.of(context).pushNamed(AppRoutes.constraints),
                child: const Text('Food restrictions in Your Needs'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
