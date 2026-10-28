import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/routing/app_routes.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/theme/app_motion.dart';
import '../../../shared/theme/app_theme.dart';
import '../../constraints/providers/constraints_provider.dart';
import '../models/recommendation_response.dart';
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
          const SizedBox(height: 4),
          LayoutBuilder(
            builder: (context, layout) {
              final scaled = MediaQuery.textScalerOf(context).scale(14);
              final vertical = layout.maxWidth < scaled * 12 + 64;
              return SegmentedButton<SearchMode>(
                key: const ValueKey('search_mode_selector'),
                direction: vertical ? Axis.vertical : Axis.horizontal,
                expandedInsets: vertical ? null : EdgeInsets.zero,
                showSelectedIcon: false,
                style: SegmentedButton.styleFrom(
                  selectedBackgroundColor: AppPalette.gold,
                  selectedForegroundColor: AppPalette.charcoal,
                  foregroundColor: AppPalette.charcoal,
                  backgroundColor: AppPalette.paper,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(4),
                  ),
                ).copyWith(animationDuration: AppMotion.duration(context, 160)),
                segments: const [
                  ButtonSegment(
                    value: SearchMode.ordinary,
                    label: Text('Ordinary'),
                  ),
                  ButtonSegment(
                    value: SearchMode.experimental,
                    label: Text('Experimental'),
                  ),
                ],
                selected: {state.searchMode},
                onSelectionChanged: (selected) {
                  ref.read(constraintsProvider.notifier).setCraving(_text.text);
                  ref
                      .read(recommendationsProvider.notifier)
                      .setSearchMode(selected.single);
                  FocusScope.of(context).unfocus();
                },
              );
            },
          ),
          AnimatedSize(
            duration: AppMotion.duration(context, 160),
            alignment: Alignment.topLeft,
            child: state.searchMode == SearchMode.experimental
                ? const Padding(
                    padding: EdgeInsets.symmetric(vertical: 8),
                    child: Text(
                      'Experimental looks more closely at recipe ingredients and preparation. Results may still miss your craving.',
                    ),
                  )
                : const SizedBox.shrink(),
          ),
          const SizedBox(height: 8),
          const Text(
            'Cravings guide the order. Your pantry, budget and selected restrictions still apply.',
          ),
          Wrap(
            spacing: 8,
            children: [
              FilledButton(
                onPressed: busy
                    ? null
                    : () {
                        ref
                            .read(constraintsProvider.notifier)
                            .setCraving(_text.text);
                        FocusScope.of(context).unfocus();
                        ref
                            .read(recommendationsProvider.notifier)
                            .fetchRecommendations(
                              force:
                                  state.searchMode == SearchMode.experimental &&
                                  state.response?.experimentalStatus ==
                                      'fallback',
                            );
                      },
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
