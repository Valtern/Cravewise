import 'dart:ui' as ui;

import 'package:cravewise/shared/widgets/grain_background.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

Widget _scene({
  Size size = const Size(120, 180),
  double pixelRatio = 2,
  double scene = 0,
  double entrance = 1,
}) => MediaQuery(
  data: MediaQueryData(devicePixelRatio: pixelRatio),
  child: Directionality(
    textDirection: TextDirection.ltr,
    child: Center(
      child: SizedBox.fromSize(
        size: size,
        child: GrainBackground(
          scene: scene,
          entrance: entrance,
          child: const SizedBox.expand(),
        ),
      ),
    ),
  ),
);

ui.Image _texture(WidgetTester tester) =>
    tester.widget<RawImage>(find.byType(RawImage)).image!;

void main() {
  testWidgets('grain texture survives motion and releases replaced images', (
    tester,
  ) async {
    await tester.pumpWidget(_scene());
    final original = _texture(tester);
    expect(original.width, 240);
    expect(original.height, 360);

    await tester.pumpWidget(_scene(scene: 2.5, entrance: 0.4));
    expect(_texture(tester), same(original));

    await tester.pumpWidget(_scene(size: const Size(160, 180)));
    final resized = _texture(tester);
    expect(resized.width, 320);
    expect(resized.height, 360);
    expect(original.debugDisposed, isTrue);

    await tester.pumpWidget(_scene(size: const Size(160, 180), pixelRatio: 3));
    final scaled = _texture(tester);
    expect(scaled.width, 480);
    expect(scaled.height, 540);
    expect(resized.debugDisposed, isTrue);

    await tester.pumpWidget(const SizedBox.shrink());
    expect(scaled.debugDisposed, isTrue);
    expect(tester.takeException(), isNull);
  });

  testWidgets('grain pixels are deterministic after recreating the viewport', (
    tester,
  ) async {
    await tester.pumpWidget(_scene());
    final first = await tester.runAsync(() => _texture(tester).toByteData());
    await tester.pumpWidget(const SizedBox.shrink());
    await tester.pumpWidget(_scene());
    final second = await tester.runAsync(() => _texture(tester).toByteData());
    expect(first, isNotNull);
    expect(second, isNotNull);
    expect(
      second!.buffer.asUint8List(),
      orderedEquals(first!.buffer.asUint8List()),
    );
    expect(tester.takeException(), isNull);
  });
}
