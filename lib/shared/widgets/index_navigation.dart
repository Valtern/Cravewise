import 'package:flutter/material.dart';
import '../theme/app_motion.dart';
import '../theme/app_theme.dart';

class IndexNavigation extends StatelessWidget {
  const IndexNavigation({
    super.key,
    required this.page,
    required this.pageCount,
    required this.onPageSelected,
  });
  final int page;
  final int pageCount;
  final ValueChanged<int> onPageSelected;
  @override
  Widget build(BuildContext context) => Column(
    children: [
      const SizedBox(height: 12),
      LayoutBuilder(
        builder: (context, constraints) {
          final pages = {
            1,
            pageCount,
            page - 1,
            page,
            page + 1,
          }.where((page) => page >= 1 && page <= pageCount).toList()..sort();
          double rowWidth() {
            final gaps = List.generate(
              pages.length - 1,
              (i) => pages[i + 1] - pages[i] > 1 ? 1 : 0,
            ).fold(0, (a, b) => a + b);
            return 96 + pages.length * 48 + gaps * 24;
          }

          // Keep current/last shortcuts; drop neighbours before compact fallback.
          for (final candidate in [page - 1, page + 1, 1]) {
            if (rowWidth() <= constraints.maxWidth) break;
            if (candidate != page && candidate != pageCount) {
              pages.remove(candidate);
            }
          }
          final compact = rowWidth() > constraints.maxWidth;
          return Row(
            key: const ValueKey('index_navigation_row'),
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              IconButton(
                tooltip: 'Previous page',
                onPressed: page > 1 ? () => onPageSelected(page - 1) : null,
                icon: const Icon(Icons.chevron_left),
              ),
              if (compact)
                Expanded(
                  child: Center(
                    child: Semantics(
                      label: 'Page $page of $pageCount',
                      selected: true,
                      excludeSemantics: true,
                      child: Text('$page / $pageCount'),
                    ),
                  ),
                ),
              if (!compact)
                for (var i = 0; i < pages.length; i++) ...[
                  if (i > 0 && pages[i] - pages[i - 1] > 1)
                    const SizedBox(width: 24, child: Center(child: Text('…'))),
                  AnimatedContainer(
                    duration: AppMotion.duration(context, 180),
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      gradient: pages[i] == page
                          ? RadialGradient(
                              radius: 0.7,
                              colors: [
                                AppPalette.gold.withValues(alpha: 0.26),
                                AppPalette.gold.withValues(alpha: 0.10),
                                AppPalette.gold.withValues(alpha: 0),
                              ],
                              stops: const [0, 0.55, 1],
                            )
                          : null,
                    ),
                    child: SizedBox(
                      width: 48,
                      height: 48,
                      child: TextButton(
                        key: ValueKey('index_page_${pages[i]}'),
                        style: TextButton.styleFrom(
                          minimumSize: const Size(48, 48),
                          padding: EdgeInsets.zero,
                        ),
                        onPressed: () => onPageSelected(pages[i]),
                        child: Semantics(
                          label: 'Page ${pages[i]} of $pageCount',
                          selected: pages[i] == page,
                          excludeSemantics: true,
                          child: Text(
                            '${pages[i]}',
                            style: TextStyle(
                              fontWeight: pages[i] == page
                                  ? FontWeight.w700
                                  : FontWeight.w500,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                ],
              IconButton(
                tooltip: 'Next page',
                onPressed: page < pageCount
                    ? () => onPageSelected(page + 1)
                    : null,
                icon: const Icon(Icons.chevron_right),
              ),
            ],
          );
        },
      ),
    ],
  );
}
