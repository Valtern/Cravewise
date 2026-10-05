import 'dart:ui' as ui;

import 'package:cravewise/shared/widgets/grain_background.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

Widget _scene({
  Size size = const Size(120, 180),
  double pixelRatio = 2,
  double scene = 0,
  double entrance = 1,
  bool reduced = false,
}) => MediaQuery(
  data: MediaQueryData(
    devicePixelRatio: pixelRatio,
    disableAnimations: reduced,
  ),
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
  testWidgets('farm approaches in depth while retaining artwork and grain', (
    tester,
  ) async {
    Transform depth(String layer) =>
        tester.widget<Transform>(find.byKey(ValueKey('farm_depth_$layer')));
    Transform offset(String layer) =>
        tester.widget<Transform>(find.byKey(ValueKey('farm_offset_$layer')));
    await tester.pumpWidget(_scene(entrance: 0));
    final texture = _texture(tester);
    final painters = tester
        .widgetList<CustomPaint>(find.byType(CustomPaint))
        .map((p) => p.painter.runtimeType)
        .toList();
    expect(depth('farm').transform.storage[0], lessThan(1));
    expect(
      depth('wheat').transform.storage[0],
      lessThan(depth('hills').transform.storage[0]),
    );
    expect(
      offset('wheat').transform.storage[13],
      greaterThan(offset('farm').transform.storage[13]),
    );
    expect(find.byType(Opacity), findsNothing);
    await tester.pumpWidget(_scene(entrance: 0.5));
    expect(_texture(tester), same(texture));
    expect(depth('farm').transform.storage[0], greaterThan(0.88));
    expect(offset('wheat').transform.storage[13], lessThan(90));
    await tester.pumpWidget(_scene());
    for (final layer in ['hills', 'farm', 'fields', 'wheat']) {
      expect(depth(layer).transform.storage[0], 1);
      expect(offset(layer).transform.storage[13], 0);
    }
    expect(
      tester
          .widgetList<CustomPaint>(find.byType(CustomPaint))
          .map((p) => p.painter.runtimeType),
      painters,
    );
    await tester.pumpWidget(_scene(scene: 3, entrance: 0, reduced: true));
    for (final layer in ['hills', 'farm', 'fields', 'wheat']) {
      expect(depth(layer).transform.storage[0], 1);
      expect(offset(layer).transform.storage[12], 0);
      expect(offset(layer).transform.storage[13], 0);
    }
    expect(_texture(tester), same(texture));
    expect(tester.binding.hasScheduledFrame, isFalse);
    expect(tester.takeException(), isNull);
  });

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
