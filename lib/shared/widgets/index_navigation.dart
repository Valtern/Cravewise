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
      Text(
        'Page $page of $pageCount',
        style: Theme.of(context).textTheme.bodyMedium,
      ),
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
                Expanded(child: Center(child: Text('$page / $pageCount'))),
              if (!compact)
                for (var i = 0; i < pages.length; i++) ...[
                  if (i > 0 && pages[i] - pages[i - 1] > 1)
                    const SizedBox(width: 24, child: Center(child: Text('…'))),
                  Semantics(
                    selected: pages[i] == page,
                    child: AnimatedContainer(
                      duration: AppMotion.duration(context, 180),
                      decoration: BoxDecoration(
                        color: pages[i] == page
                            ? AppPalette.gold
                            : Colors.transparent,
                        borderRadius: BorderRadius.circular(4),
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
                          child: Text('${pages[i]}'),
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
