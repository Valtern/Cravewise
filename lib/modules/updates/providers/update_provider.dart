import 'dart:async';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/app_release.dart';
import '../services/update_service.dart';

enum UpdatePhase {
  idle,
  checking,
  current,
  available,
  downloading,
  ready,
  error,
}

class UpdateState {
  const UpdateState({
    this.installed,
    this.release,
    this.phase = UpdatePhase.idle,
    this.progress,
    this.message,
  });
  final InstalledApp? installed;
  final AppRelease? release;
  final UpdatePhase phase;
  final double? progress;
  final String? message;
  bool get available =>
      installed != null &&
      release != null &&
      release!.versionCode > installed!.versionCode;
}

final updateProvider = StateNotifierProvider<UpdateController, UpdateState>(
  (ref) => UpdateController(ref.watch(updateServiceProvider)),
);

class UpdateController extends StateNotifier<UpdateState> {
  UpdateController(this._service) : super(const UpdateState()) {
    if (supported) unawaited(check());
  }
  final UpdateService _service;
  String? _downloadPath;
  CancelToken? _cancel;
  bool get supported => _service.supported;

  Future<void> check({bool manual = false}) async {
    if (!supported ||
        state.phase == UpdatePhase.checking ||
        state.phase == UpdatePhase.downloading) {
      return;
    }
    final previous = state;
    var installed = previous.installed;
    state = UpdateState(
      installed: state.installed,
      release: state.release,
      phase: UpdatePhase.checking,
    );
    try {
      installed = await _service.installedApp();
      final release = await _service.check();
      if (!mounted) return;
      // A fresh check invalidates an older cached APK even if the version stays the same.
      _downloadPath = null;
      state = UpdateState(
        installed: installed,
        release: release,
        phase: release.versionCode > installed.versionCode
            ? UpdatePhase.available
            : UpdatePhase.current,
      );
    } catch (_) {
      if (!mounted) return;
      state = UpdateState(
        installed: installed,
        release: previous.release,
        phase: manual ? UpdatePhase.error : previous.phase,
        message: manual
            ? 'Could not check for updates. Please retry later.'
            : null,
      );
    }
  }

  Future<void> downloadAndInstall() async {
    if (!supported ||
        !state.available ||
        state.phase == UpdatePhase.downloading ||
        state.phase == UpdatePhase.checking) {
      return;
    }
    final installed = state.installed;
    final release = state.release!;
    try {
      if (_downloadPath == null) {
        _cancel = CancelToken();
        state = UpdateState(
          installed: installed,
          release: release,
          phase: UpdatePhase.downloading,
        );
        _downloadPath = await _service.download(release, (received, total) {
          if (!mounted) return;
          state = UpdateState(
            installed: installed,
            release: release,
            phase: UpdatePhase.downloading,
            progress: total > 0 ? (received / total).clamp(0, 1) : null,
          );
        }, _cancel!);
      }
      if (!mounted) return;
      final opened = await _service.install(_downloadPath!, release);
      if (!mounted) return;
      state = UpdateState(
        installed: installed,
        release: release,
        phase: UpdatePhase.ready,
        message: opened
            ? 'Complete installation in the Android system screen.'
            : 'Allow installs from CraveWise in Android settings, then tap Install downloaded update.',
      );
    } catch (_) {
      _downloadPath = null;
      if (mounted) {
        state = UpdateState(
          installed: installed,
          release: release,
          phase: UpdatePhase.error,
          message:
              'The update could not be verified or installed. Please retry.',
        );
      }
    }
  }

  @override
  void dispose() {
    _cancel?.cancel();
    super.dispose();
  }
}
