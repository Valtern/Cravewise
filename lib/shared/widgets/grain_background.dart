import 'dart:math' as math;
import 'dart:ui' as ui;

import 'package:flutter/material.dart';

import '../theme/app_motion.dart';
import '../theme/app_theme.dart';

/// Static paper texture and native artwork. Only layer transforms move.
class GrainBackground extends StatelessWidget {
  const GrainBackground({
    super.key,
    required this.child,
    this.scene = 0,
    this.entrance = 1,
  });

  final Widget child;
  final double scene;
  final double entrance;

  @override
  Widget build(BuildContext context) {
    final reduced = AppMotion.reduced(context);
    return Stack(
      children: [
        const Positioned.fill(
          child: IgnorePointer(
            child: ClipRect(child: RepaintBoundary(child: _PaperTexture())),
          ),
        ),
        for (final layer in _LandscapeLayer.values) _landscape(layer, reduced),
        child,
      ],
    );
  }

  Widget _landscape(_LandscapeLayer layer, bool reduced) {
    final progress = reduced
        ? 1.0
        : Interval(
            layer.index * 0.045,
            1,
            curve: Curves.easeOutCubic,
          ).transform(entrance.clamp(0, 1));
    final (distantScale, approach) = switch (layer) {
      _LandscapeLayer.hills => (0.98, 6.0),
      _LandscapeLayer.farm => (0.88, 18.0),
      _LandscapeLayer.fields => (0.92, 30.0),
      _LandscapeLayer.wheat => (0.84, 90.0),
    };
    // Bottom anchoring opens the distant framing; the foreground arrives with
    // stronger depth. Artwork stays retained inside the moving transforms.
    return Positioned.fill(
      child: IgnorePointer(
        child: ClipRect(
          child: Transform.translate(
            key: ValueKey('farm_offset_${layer.name}'),
            offset: Offset(
              reduced ? 0 : -scene * (layer.index + 1) * 7,
              approach * (1 - progress),
            ),
            child: Transform.scale(
              key: ValueKey('farm_depth_${layer.name}'),
              scale: distantScale + (1 - distantScale) * progress,
              alignment: Alignment.bottomCenter,
              child: RepaintBoundary(
                child: CustomPaint(painter: _LandscapePainter(layer)),
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// Profiling found expensive raster replay of the retained grain display list.
/// Keep one image at the current viewport size and DPR so moving scenery and
/// content can composite it without replaying thousands of translucent marks.
class _PaperTexture extends StatefulWidget {
  const _PaperTexture();

  @override
  State<_PaperTexture> createState() => _PaperTextureState();
}

class _PaperTextureState extends State<_PaperTexture> {
  ui.Image? _image;
  Size? _size;
  double? _pixelRatio;

  @override
  void dispose() {
    _image?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final pixelRatio = MediaQuery.devicePixelRatioOf(context);
    return LayoutBuilder(
      builder: (_, constraints) {
        final size = constraints.biggest;
        if (size.isEmpty) return const SizedBox.expand();
        if (_size != size || _pixelRatio != pixelRatio) {
          final recorder = ui.PictureRecorder();
          final canvas = Canvas(recorder)..scale(pixelRatio);
          const _GrainPainter().paint(canvas, size);
          final picture = recorder.endRecording();
          final image = picture.toImageSync(
            (size.width * pixelRatio).ceil(),
            (size.height * pixelRatio).ceil(),
          );
          picture.dispose();
          _image?.dispose();
          _image = image;
          _size = size;
          _pixelRatio = pixelRatio;
        }
        return RawImage(
          image: _image,
          width: size.width,
          height: size.height,
          scale: pixelRatio,
          fit: BoxFit.fill,
          filterQuality: FilterQuality.none,
        );
      },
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
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

enum _LandscapeLayer { hills, farm, fields, wheat }

class _LandscapePainter extends CustomPainter {
  const _LandscapePainter(this.layer);
  final _LandscapeLayer layer;

  @override
  void paint(Canvas canvas, Size size) {
    final w = size.width;
    final h = size.height;
    final wash = Paint()..style = PaintingStyle.fill;
    switch (layer) {
      case _LandscapeLayer.hills:
        canvas.drawCircle(
          Offset(w * 0.86, h * 0.19),
          33,
          wash..color = AppPalette.gold.withValues(alpha: 0.09),
        );
        for (var ridge = 0; ridge < 3; ridge++) {
          final base = h - 126 + ridge * 26;
          final path = Path()
            ..moveTo(-90, h + 30)
            ..lineTo(-90, base)
            ..cubicTo(
              w * 0.18,
              base - 54,
              w * 0.25,
              base + 28,
              w * 0.48,
              base - 16,
            )
            ..cubicTo(
              w * 0.74,
              base - 58,
              w * 0.86,
              base + 4,
              w + 100,
              base - 27,
            )
            ..lineTo(w + 100, h + 30)
            ..close();
          canvas.drawPath(
            path,
            wash..color = AppPalette.sage.withValues(alpha: 0.055),
          );
        }
      case _LandscapeLayer.farm:
        // A tiny muted farm on the horizon, with uneven roof edges.
        final x = w * 0.78;
        final y = h - 139;
        canvas.drawPath(
          Path()
            ..moveTo(x - 22, y)
            ..lineTo(x - 22, y - 18)
            ..lineTo(x - 27, y - 18)
            ..lineTo(x - 4, y - 36)
            ..lineTo(x + 19, y - 18)
            ..lineTo(x + 15, y - 17)
            ..lineTo(x + 15, y)
            ..close(),
          wash..color = AppPalette.olive.withValues(alpha: 0.18),
        );
        canvas.drawRRect(
          RRect.fromRectAndCorners(
            Rect.fromLTWH(x + 20, y - 39, 15, 39),
            topLeft: const Radius.circular(8),
            topRight: const Radius.circular(9),
          ),
          wash..color = AppPalette.amber.withValues(alpha: 0.16),
        );
        canvas.drawRect(
          Rect.fromLTWH(x - 9, y - 13, 9, 13),
          wash..color = AppPalette.parchment.withValues(alpha: 0.7),
        );
      case _LandscapeLayer.fields:
        for (var strip = 0; strip < 5; strip++) {
          final y = h - 109 + strip * 20;
          canvas.drawPath(
            Path()
              ..moveTo(-100, y + 26)
              ..cubicTo(w * 0.24, y - 26, w * 0.6, y + 40, w + 100, y - 12)
              ..lineTo(w + 100, y + 7)
              ..cubicTo(w * 0.6, y + 54, w * 0.24, y - 5, -100, y + 44)
              ..close(),
            wash
              ..color = (strip.isEven ? AppPalette.gold : AppPalette.sage)
                  .withValues(alpha: 0.075),
          );
        }
        final fence = Paint()
          ..color = AppPalette.olive.withValues(alpha: 0.15)
          ..strokeWidth = 1.4
          ..strokeCap = StrokeCap.round;
        for (var i = 0; i < 8; i++) {
          final x = w * 0.05 + i * 19;
          final y = h - 81 - math.sin(i * 0.35) * 6;
          canvas.drawLine(Offset(x, y - 17), Offset(x + 1, y + 6), fence);
          if (i < 7) {
            for (final rail in [4.0, 12.0]) {
              canvas.drawLine(
                Offset(x, y - rail),
                Offset(x + 20, y - rail - 2),
                fence,
              );
            }
          }
        }
      case _LandscapeLayer.wheat:
        _paintWheat(canvas, size);
    }
  }

  void _paintWheat(Canvas canvas, Size size) {
    final random = math.Random(41);
    final stem = Paint()
      ..color = AppPalette.olive.withValues(alpha: 0.32)
      ..style = PaintingStyle.stroke
      ..strokeWidth = 0.9
      ..strokeCap = StrokeCap.round;
    final seedPaint = Paint()..color = AppPalette.amber.withValues(alpha: 0.42);
    for (final side in [-1.0, 1.0]) {
      for (var i = 0; i < 8; i++) {
        final x = side < 0 ? i * 6.0 : size.width + 35 - i * 6;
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
    for (var i = 0; i < (size.width + 100) / 7; i++) {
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
  bool shouldRepaint(covariant _LandscapePainter oldDelegate) =>
      layer != oldDelegate.layer;
}
