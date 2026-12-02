import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_exception.dart';
import '../../../shared/widgets/app_panel.dart';
import '../../../shared/widgets/index_navigation.dart';
import '../../../shared/widgets/section_heading.dart';
import '../models/recommendation_response.dart';
import '../providers/recommendations_provider.dart';
import 'meal_results_list.dart';

class IncompleteCostSection extends ConsumerStatefulWidget {
  const IncompleteCostSection({
    super.key,
    required this.budget,
    required this.hasCraving,
  });

  final int budget;
  final bool hasCraving;

  @override
  ConsumerState<IncompleteCostSection> createState() =>
      _IncompleteCostSectionState();
}

class _IncompleteCostSectionState extends ConsumerState<IncompleteCostSection> {
  static const _pageSize = 5;
  static const _batchSize = 25;
  bool _opened = false;
  bool _loading = false;
  bool _unsupported = false;
  bool _needsRefresh = false;
  String? _error;
  IncompleteCostPage? _data;
  int _visiblePage = 1;
  int _requestedPage = 1;
  int _offset = 0;
  int _requestId = 0;

  void _close() {
    setState(() {
      _requestId++;
      _opened = false;
      _loading = false;
      _unsupported = false;
      _needsRefresh = false;
      _error = null;
      _data = null;
      _visiblePage = 1;
      _requestedPage = 1;
      _offset = 0;
    });
  }

  Future<void> _showPage(int page) async {
    final strict = ref.read(recommendationsProvider);
    if (_loading ||
        strict.isLoading ||
        strict.isLoadingMore ||
        strict.isRateLimited) {
      return;
    }
    final offset = ((page - 1) * _pageSize ~/ _batchSize) * _batchSize;
    if (_data != null && offset == _offset) {
      setState(() {
        _error = null;
        _visiblePage = page;
      });
      return;
    }

    final requestId = ++_requestId;
    setState(() {
      _opened = true;
      _loading = true;
      _error = null;
      _requestedPage = page;
    });
    IncompleteCostPage? data;
    String? error;
    var unsupported = false;
    try {
      data = await ref
          .read(recommendationsProvider.notifier)
          .fetchIncompleteCosts(limit: _batchSize, offset: offset);
    } on ApiException catch (e) {
      unsupported = e.statusCode == 404 || e.statusCode == 405;
      error = switch (e) {
        _ when unsupported =>
          'This server version has yet to add price browsing.',
        ApiRateLimitException() =>
          'Too many requests. Try again when the wait ends.',
        _ => 'Could not load recipes with incomplete prices.',
      };
    } catch (_) {
      error = 'Could not load recipes with incomplete prices.';
    }
    if (!mounted || requestId != _requestId) return;
    final current = ref.read(recommendationsProvider);
    if (current.generation != strict.generation || current.isStale) return;

    setState(() {
      _loading = false;
      _unsupported = unsupported;
      _needsRefresh = false;
      _error = error;
      if (unsupported) _data = null;
      if (data == null) return;
      if (data.guidance == null) {
        final revision = data.confirmedPriceRevision;
        if (revision == null || data.revision?.isNotEmpty != true) {
          _data = null;
          _unsupported = true;
          _error = 'This server version can’t verify prices for browsing.';
          return;
        }
        if (revision != current.response?.confirmedPriceRevision) {
          _data = null;
          _needsRefresh = true;
          _error = 'Refresh recommendations to verify prices before browsing.';
          return;
        }
      }
      if (_data != null &&
          data.guidance == null &&
          (_data!.revision != data.revision || _data!.total != data.total)) {
        _data = null;
        _requestedPage = 1;
        _error = 'Recipe prices changed. Retry to start from the first page.';
        return;
      }
      _data = data;
      _visiblePage = page;
      _offset = offset;
    });
  }

  @override
  Widget build(BuildContext context) {
    final strict = ref.watch(recommendationsProvider);
    final wait = strict.remainingCooldownSeconds;
    final busy =
        _loading || wait > 0 || strict.isLoading || strict.isLoadingMore;
    final data = strict.isLoading ? null : _data;
    final guidance = switch (data?.guidance) {
      'restriction_guidance' =>
        'Set food restrictions in Your Needs before browsing these recipes.',
      'food_safety_guidance' =>
        'Craving search can’t assess food safety. Clear the craving to browse recipes.',
      _ => null,
    };
    final status = _loading
        ? 'Loading recipes with incomplete prices…'
        : _error ??
              guidance ??
              (data == null
                  ? null
                  : data.total == 0
                  ? 'No recipes with incomplete prices for these needs.'
                  : '${data.total} ${data.total == 1 ? 'recipe' : 'recipes'} to browse');

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        AppPanel(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Semantics(
                header: true,
                child: const SectionHeading(
                  title: 'Recipes with incomplete prices',
                ),
              ),
              const SizedBox(height: 8),
              Text(
                'Some prices or amounts are missing. Known subtotals use '
                'available estimates. The full cost may exceed '
                '${formatEstimatedTwd(widget.budget.toString())}.',
              ),
              if (widget.hasCraving) ...[
                const SizedBox(height: 8),
                const Text(
                  'Sorted by pantry overlap, independently of your craving.',
                ),
              ],
              if (status != null) ...[
                const SizedBox(height: 12),
                Semantics(liveRegion: true, child: Text(status)),
              ],
              if (_loading) ...[
                const SizedBox(height: 8),
                const LinearProgressIndicator(minHeight: 2),
              ],
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  if (!_opened)
                    OutlinedButton(
                      onPressed: busy ? null : () => _showPage(1),
                      child: const Text(
                        'Browse recipes with incomplete prices',
                      ),
                    ),
                  if (_error != null && !_unsupported)
                    OutlinedButton(
                      onPressed: busy
                          ? null
                          : _needsRefresh
                          ? () => ref
                                .read(recommendationsProvider.notifier)
                                .fetchRecommendations(force: true)
                          : () => _showPage(_requestedPage),
                      child: Text(
                        wait > 0
                            ? 'Retry in ${wait}s'
                            : _needsRefresh
                            ? 'Refresh recommendations'
                            : 'Retry browsing',
                      ),
                    ),
                  if (_opened)
                    TextButton(
                      onPressed: _close,
                      child: const Text('Hide these recipes'),
                    ),
                ],
              ),
            ],
          ),
        ),
        if (data != null && data.recipes.isNotEmpty && guidance == null) ...[
          const SizedBox(height: 8),
          MealResultsList(
            meals: data.recipes
                .skip((_visiblePage - 1) * _pageSize - _offset)
                .take(_pageSize)
                .toList(growable: false),
            height: (MediaQuery.sizeOf(context).height * 0.52).clamp(260, 1000),
            startNumber: (_visiblePage - 1) * _pageSize + 1,
          ),
          if (data.total > _pageSize)
            Semantics(
              label: 'Pages of recipes with incomplete prices',
              container: true,
              child: ExcludeFocus(
                excluding: busy,
                child: AbsorbPointer(
                  absorbing: busy,
                  child: IndexNavigation(
                    page: _visiblePage,
                    pageCount: (data.total + _pageSize - 1) ~/ _pageSize,
                    onPageSelected: _showPage,
                  ),
                ),
              ),
            ),
        ],
      ],
    );
  }
}
