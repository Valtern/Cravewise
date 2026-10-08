import 'package:flutter/gestures.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/routing/app_routes.dart';
import '../../modules/constraints/pages/constraints_page.dart';
import '../../modules/dashboard/pages/dashboard_page.dart';
import '../../modules/pantry/pages/pantry_page.dart';
import '../../modules/recommendations/pages/recommendations_page.dart';
import '../../modules/settings/pages/settings_page.dart';
import '../widgets/grain_background.dart';
import 'app_scaffold.dart';

/// A single landscape and bottom bar around the existing named screen routes.
class PrimaryShell extends StatefulWidget {
  const PrimaryShell({super.key, required this.initialRoute});
  final String initialRoute;
  @override
  State<PrimaryShell> createState() => _PrimaryShellState();
}

class _PrimaryShellState extends State<PrimaryShell>
    with SingleTickerProviderStateMixin {
  final _navigator = GlobalKey<NavigatorState>();
  late final _observer = _PrimaryObserver(_routeChanged);
  late String _route = widget.initialRoute;
  late String _selected = AppRoutes.primary.contains(_route)
      ? _route
      : AppRoutes.dashboard;
  double _direction = 1;
  late final _entry = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 620),
  );
  bool _started = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _entry.stop();
      _entry.value = 1;
    } else if (!_started) {
      _entry.forward();
    }
    _started = true;
  }

  @override
  void dispose() {
    _entry.dispose();
    super.dispose();
  }

  void _routeChanged(String route) {
    // Navigator observers may run while the navigator is building.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      setState(() {
        _route = route;
        if (AppRoutes.primary.contains(route)) _selected = route;
      });
      // The outer auth navigator stays in place while inner sections change.
      if (kIsWeb) {
        SystemNavigator.routeInformationUpdated(uri: Uri.parse(route));
      }
    });
  }

  void _select(String route) {
    if (route == _route) return;
    FocusManager.instance.primaryFocus?.unfocus();
    _navigator.currentState!.pushReplacementNamed(route);
  }

  Route<void> _makeRoute(RouteSettings settings) {
    final from = AppRoutes.primary.indexOf(_route);
    final to = AppRoutes.primary.indexOf(settings.name ?? '');
    final lateral = from >= 0 && to >= 0 && from != to;
    final direction = to > from ? 1.0 : -1.0;
    if (lateral) _direction = direction;
    final page = switch (settings.name) {
      AppRoutes.pantry => const PantryPage(),
      AppRoutes.constraints => const ConstraintsPage(),
      AppRoutes.recommendations => const RecommendationsPage(),
      AppRoutes.settings => const SettingsPage(),
      _ => const DashboardPage(),
    };
    final reduced = MediaQuery.disableAnimationsOf(context);
    return PageRouteBuilder<void>(
      settings: settings,
      transitionDuration: reduced
          ? Duration.zero
          : const Duration(milliseconds: 300),
      reverseTransitionDuration: reduced
          ? Duration.zero
          : const Duration(milliseconds: 300),
      pageBuilder: (_, _, _) => page,
      transitionsBuilder: (context, animation, secondary, child) {
        if (MediaQuery.disableAnimationsOf(context)) return child;
        final progress = animation.drive(
          CurveTween(curve: Curves.easeOutCubic),
        );
        // Both outgoing and incoming content travel in the same direction.
        return AnimatedBuilder(
          animation: Listenable.merge([progress, secondary]),
          child: child,
          builder: (_, child) => FractionalTranslation(
            key: ValueKey('primary_transition_${settings.name}'),
            translation: Offset(
              (lateral ? direction * 0.16 * (1 - progress.value) : 0) -
                  _direction *
                      0.16 *
                      Curves.easeOutCubic.transform(secondary.value),
              0,
            ),
            child: Opacity(
              opacity:
                  const Interval(
                    0.20,
                    1,
                    curve: Curves.easeOutCubic,
                  ).transform(animation.value) *
                  (1 -
                      const Interval(
                        0,
                        0.38,
                        curve: Curves.easeOutCubic,
                      ).transform(secondary.value)),
              child: child,
            ),
          ),
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    final reduced = MediaQuery.disableAnimationsOf(context);
    return PopScope(
      canPop:
          _route == AppRoutes.dashboard &&
          !(_navigator.currentState?.canPop() ?? false),
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) {
          if (_navigator.currentState!.canPop()) {
            _navigator.currentState!.pop();
          } else if (_route != AppRoutes.dashboard) {
            _select(AppRoutes.dashboard);
          }
        }
      },
      child: TweenAnimationBuilder<double>(
        tween: Tween(end: AppRoutes.primary.indexOf(_selected).toDouble()),
        duration: reduced ? Duration.zero : const Duration(milliseconds: 360),
        curve: Curves.easeOutCubic,
        builder: (context, scene, child) => AnimatedBuilder(
          animation: _entry,
          child: child,
          builder: (context, child) => GrainBackground(
            scene: reduced ? 0 : scene,
            entrance: reduced ? 1 : _entry.value,
            child: child!,
          ),
        ),
        child: Scaffold(
          backgroundColor: Colors.transparent,
          body: ClipRect(
            child: RawGestureDetector(
              gestures: {
                _TabSwipeRecognizer:
                    GestureRecognizerFactoryWithHandlers<_TabSwipeRecognizer>(
                      _TabSwipeRecognizer.new,
                      (recognizer) => recognizer.onSwipe = (forward) {
                        if (!AppRoutes.primary.contains(_route)) return;
                        final index =
                            AppRoutes.primary.indexOf(_selected) +
                            (forward ? 1 : -1);
                        if (index >= 0 && index < AppRoutes.primary.length) {
                          _select(AppRoutes.primary[index]);
                        }
                      },
                    ),
              },
              child: PrimaryContent(
                child: AnimatedBuilder(
                  animation: _entry,
                  child: Navigator(
                    key: _navigator,
                    initialRoute: widget.initialRoute,
                    onGenerateInitialRoutes: (_, route) => [
                      _makeRoute(RouteSettings(name: route)),
                    ],
                    onGenerateRoute: _makeRoute,
                    observers: [_observer],
                  ),
                  builder: (_, child) {
                    final progress = reduced
                        ? 1.0
                        : const Interval(
                            0.22,
                            0.94,
                            curve: Curves.easeOutCubic,
                          ).transform(_entry.value);
                    return Opacity(
                      opacity: 0.35 + progress * 0.65,
                      child: Transform.translate(
                        key: const ValueKey('farm_content_settle'),
                        offset: Offset(0, 8 * (1 - progress)),
                        child: child,
                      ),
                    );
                  },
                ),
              ),
            ),
          ),
          bottomNavigationBar: PrimaryNavigationBar(
            currentRoute: _selected,
            onSelected: _select,
          ),
        ),
      ),
    );
  }
}

class _PrimaryObserver extends NavigatorObserver {
  _PrimaryObserver(this.onChanged);
  final ValueChanged<String> onChanged;

  void _pageChanged(Route<dynamic>? route) {
    // Dropdowns, menus and dialogs are PopupRoutes, even when named. Their
    // lifecycle does not navigate away from the underlying content page.
    if (route is PageRoute && route.settings.name != null) {
      onChanged(route.settings.name!);
    }
  }

  @override
  void didPush(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      _pageChanged(route);
  @override
  void didPop(Route<dynamic> route, Route<dynamic>? previousRoute) =>
      _pageChanged(previousRoute);
  @override
  void didReplace({Route<dynamic>? newRoute, Route<dynamic>? oldRoute}) =>
      _pageChanged(newRoute);
}

/// Wait beyond a normal control's slop: sliders and vertical lists win first.
/// Only deliberate horizontal touch drags can switch sections; mouse selection
/// and assistive gestures retain their normal behavior.
class _TabSwipeRecognizer extends OneSequenceGestureRecognizer {
  ValueChanged<bool>? onSwipe;
  Offset? _origin;
  Offset _delta = Offset.zero;
  int? _pointer;
  @override
  void addAllowedPointer(PointerDownEvent event) {
    if (_pointer != null || event.kind != PointerDeviceKind.touch) return;
    _pointer = event.pointer;
    _origin = event.position;
    _delta = Offset.zero;
    startTrackingPointer(event.pointer);
  }

  @override
  void handleEvent(PointerEvent event) {
    if (event.pointer != _pointer) return;
    if (event is PointerMoveEvent) {
      _delta = event.position - _origin!;
      if (_delta.dy.abs() > 28) {
        resolve(GestureDisposition.rejected);
        stopTrackingPointer(event.pointer);
      } else if (_delta.dx.abs() >= 64 &&
          _delta.dx.abs() > _delta.dy.abs() * 2.5) {
        resolve(GestureDisposition.accepted);
      }
    } else if (event is PointerUpEvent || event is PointerCancelEvent) {
      final valid =
          event is PointerUpEvent &&
          _delta.dx.abs() >= 72 &&
          _delta.dy.abs() <= 28 &&
          _delta.dx.abs() > _delta.dy.abs() * 2.5;
      resolve(
        valid ? GestureDisposition.accepted : GestureDisposition.rejected,
      );
      if (valid) onSwipe?.call(_delta.dx < 0);
      stopTrackingPointer(event.pointer);
    }
  }

  @override
  void rejectGesture(int pointer) {
    if (pointer == _pointer) stopTrackingPointer(pointer);
  }

  @override
  void acceptGesture(int pointer) {}
  @override
  void didStopTrackingLastPointer(int pointer) {
    _pointer = null;
    _origin = null;
  }

  @override
  String get debugDescription => 'primary tab swipe';
}
