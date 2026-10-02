import 'dart:math' as math;

import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// Cached procedural paper flecks and harvest silhouettes, without image assets.
class GrainBackground extends StatelessWidget {
  const GrainBackground({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        const Positioned.fill(
          child: IgnorePointer(
            child: ClipRect(
              child: RepaintBoundary(
                child: CustomPaint(painter: _GrainPainter()),
              ),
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
    canvas.drawRect(Offset.zero & size, Paint()..color = AppPalette.parchment);
    final random = math.Random(41);
    final paint = Paint();
    for (var i = 0; i < size.width * size.height / 38; i++) {
      final point = Offset(
        random.nextDouble() * size.width,
        random.nextDouble() * size.height,
      );
      paint.color = (i.isEven ? AppPalette.amber : AppPalette.olive).withValues(
        alpha: 0.035 + random.nextDouble() * 0.09,
      );
      canvas.drawCircle(point, 0.2 + random.nextDouble() * 0.65, paint);
      if (i % 9 == 0) {
        canvas.drawLine(
          point,
          point + const Offset(1.5, -2.5),
          paint..strokeWidth = 0.5,
        );
      }
    }
    final stem = Paint()
      ..color = AppPalette.olive.withValues(alpha: 0.32)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 0.9
      ..strokeCap = StrokeCap.round;
    final seedPaint = Paint()..color = AppPalette.amber.withValues(alpha: 0.42);
    for (final side in [-1.0, 1.0]) {
      for (var i = 0; i < 8; i++) {
        final x = side < 0 ? i * 6.0 : size.width - i * 6;
        final height = 60 + (i * 47 % 135).toDouble();
        final base = Offset(x, size.height + 5);
        final tip = Offset(x - side * (12 + i * 2), size.height - height);
        final path = Path()
          ..moveTo(base.dx, base.dy)
          ..quadraticBezierTo(
            x + side * 8,
            size.height - height * 0.6,
            tip.dx,
            tip.dy,
          );
        canvas.drawPath(path, stem);
        for (var grain = 0; grain < 5; grain++) {
          final anchor = Offset.lerp(tip, base, 0.07 + grain * 0.055)!;
          for (final direction in [-1.0, 1.0]) {
            final leaf = Path()
              ..moveTo(anchor.dx, anchor.dy)
              ..quadraticBezierTo(
                anchor.dx + direction * 8,
                anchor.dy - 5,
                anchor.dx + direction * 7,
                anchor.dy - 14,
              )
              ..quadraticBezierTo(
                anchor.dx + direction * 1,
                anchor.dy - 9,
                anchor.dx,
                anchor.dy,
              );
            canvas.drawPath(leaf, seedPaint);
          }
        }
      }
    }
    for (var i = 0; i < size.width / 7; i++) {
      final x = i * 7.0;
      final height = 12 + random.nextDouble() * 35;
      canvas.drawPath(
        Path()
          ..moveTo(x, size.height)
          ..quadraticBezierTo(
            x - 4,
            size.height - height * 0.7,
            x + (i.isEven ? 8 : -8),
            size.height - height,
          ),
        stem,
      );
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
