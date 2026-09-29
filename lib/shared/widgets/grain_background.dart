import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

/// A quiet paper texture drawn locally without an image or network call.
class GrainBackground extends StatelessWidget {
  const GrainBackground({super.key, required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        const Positioned.fill(
          child: IgnorePointer(child: CustomPaint(painter: _GrainPainter())),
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
    final paint = Paint()..color = AppPalette.olive.withValues(alpha: 0.055);
    for (var y = 8.0; y < size.height; y += 22) {
      for (var x = 7.0; x < size.width; x += 24) {
        final offset = ((x.toInt() * 7 + y.toInt() * 3) % 9).toDouble();
        canvas.drawCircle(Offset(x + offset, y + offset / 2), 0.55, paint);
      }
    }
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
