import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// One reusable ground texture with faint harvest strokes along the edges.
class GrainBackground extends StatelessWidget {
  const GrainBackground({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        const Positioned.fill(
          child: IgnorePointer(
            child: RepaintBoundary(
              child: CustomPaint(painter: _GrainPainter()),
            ),
          ),
        ),
        child,
      ],
    );
  }
}

class _GrainPainter extends CustomPainter {
  const _GrainPainter();

  @override
  void paint(Canvas canvas, Size size) {
    canvas.drawColor(AppPalette.parchment, BlendMode.src);
    final paint = Paint();
    for (var y = 0.0; y < size.height; y += 9) {
      for (var x = 0.0; x < size.width; x += 9) {
        final seed = (x.toInt() * 197 + y.toInt() * 101 + 37) % 97;
        paint.color = AppPalette.olive.withValues(
          alpha: 0.025 + seed % 5 * 0.008,
        );
        canvas.drawCircle(
          Offset(x + seed % 9, y + (seed * 3) % 9),
          0.35 + seed % 3 * 0.16,
          paint,
        );
      }
    }
    final stem = Paint()
      ..color = AppPalette.olive.withValues(alpha: 0.07)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.2
      ..strokeCap = StrokeCap.round;
    for (final side in [-1.0, 1.0]) {
      final x = side < 0 ? 11.0 : size.width - 11;
      final base = size.height - 20;
      canvas.drawLine(Offset(x, base), Offset(x + side * 6, base - 100), stem);
      for (var grain = 0; grain < 5; grain++) {
        final y = base - 48 - grain * 9;
        final anchor = Offset(x + side * 3, y);
        canvas.drawLine(anchor, Offset(x + side * 12, y - 9), stem);
        canvas.drawLine(anchor, Offset(x - side * 4, y - 11), stem);
      }
      canvas.drawLine(Offset(x, base), Offset(x - side * 8, base - 52), stem);
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
