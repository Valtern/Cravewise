import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';

import '../../../shared/widgets/app_panel.dart';
import '../assistant_service.dart';

/// The download belongs to the device, not an individual conversation.
class AssistantModelPanel extends StatefulWidget {
  const AssistantModelPanel({
    super.key,
    this.onStatus,
    this.compact = false,
    this.generating = false,
  });

  final ValueChanged<Map<String, dynamic>>? onStatus;
  final bool compact;
  final bool generating;

  @override
  State<AssistantModelPanel> createState() => _AssistantModelPanelState();
}

class _AssistantModelPanelState extends State<AssistantModelPanel>
    with WidgetsBindingObserver {
  final _service = const RecipeAssistantService();
  Map<String, dynamic>? _status;
  Timer? _timer;
  bool _busy = false;
  bool _foreground = true;
  bool _refreshing = false;
  bool _refreshAgain = false;
  int _lifecycleGeneration = 0;
  String? _error;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _foreground =
        WidgetsBinding.instance.lifecycleState == null ||
        WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed;
    if (_foreground) _refresh();
  }

  @override
  void didUpdateWidget(covariant AssistantModelPanel oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.generating != widget.generating) {
      _syncTimer();
      if (_foreground) _refresh();
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    _foreground = state == AppLifecycleState.resumed;
    _lifecycleGeneration++;
    _syncTimer();
    if (_foreground) _refresh();
  }

  void _syncTimer() {
    final active =
        _foreground &&
        (widget.generating ||
            _status?['downloading'] == true ||
            _status?['stage'] == 'removing');
    if (!active) {
      _timer?.cancel();
      _timer = null;
    } else {
      _timer ??= Timer.periodic(const Duration(seconds: 1), (_) => _refresh());
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _refresh() async {
    if (!_foreground) return;
    if (_refreshing) {
      _refreshAgain = true;
      return;
    }
    _refreshing = true;
    final generation = _lifecycleGeneration;
    try {
      final status = await _service.status();
      if (!mounted || !_foreground || generation != _lifecycleGeneration) {
        return;
      }
      final changed = !mapEquals(_status, status);
      if (changed || _error == 'Could not check model storage. Try again.') {
        setState(() {
          _status = status;
          if (_error == 'Could not check model storage. Try again.') {
            _error = null;
          }
        });
      }
      if (changed) widget.onStatus?.call(status);
      _syncTimer();
    } catch (_) {
      if (mounted && _foreground && generation == _lifecycleGeneration) {
        setState(() => _error = 'Could not check model storage. Try again.');
      }
    } finally {
      _refreshing = false;
      if (_refreshAgain) {
        _refreshAgain = false;
        if (mounted && _foreground) unawaited(_refresh());
      }
    }
  }

  Future<void> _perform(Future<dynamic> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } catch (_) {
      if (mounted) {
        setState(
          () => _error =
              'Could not complete the action. Check storage and try again.',
        );
      }
    } finally {
      if (mounted) {
        setState(() => _busy = false);
        await _refresh();
      }
    }
  }

  Future<void> _remove() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove the cooking model?'),
        content: const Text(
          'This frees its local storage. Download it again to use the assistant.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Keep model'),
          ),
          TextButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Remove model'),
          ),
        ],
      ),
    );
    if (confirmed == true && mounted) await _perform(_service.remove);
  }

  @override
  Widget build(BuildContext context) {
    final status = _status;
    final supported = status?['supported'] == true;
    final installed = status?['installed'] == true;
    final downloading = status?['downloading'] == true;
    final received = (status?['received'] as num?)?.toDouble() ?? 0;
    final total = (status?['total'] as num?)?.toDouble() ?? 0;
    final progress = total > 0 ? (received / total).clamp(0.0, 1.0) : null;
    final stage = status?['stage'];
    final stageText = switch (stage) {
      'verifying' => 'Checking the downloaded model...',
      'cancelling' => 'Cancelling download...',
      'removing' => 'Removing the model...',
      'error' => (status?['message'] is String &&
              (status!['message'] as String).isNotEmpty)
          ? status['message'] as String
          : 'The model operation failed. Check your connection and storage, then try again.',
      'cancelled' => 'Download cancelled. You can start it again.',
      _ => null,
    };
    final contents = Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        if (!widget.compact) ...[
          Text(
            'Ask Tony (experimental)',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
        ],
        const Text(
          'Tony can give incorrect advice. Check the original recipe and the sources in each reply.',
        ),
        const SizedBox(height: 8),
        if (status == null)
          const Text('Checking model storage...')
        else if (!supported)
          const Text(
            'Local answers need a compatible 64-bit ARM phone with Android 11 or later. You can still read the recipe.',
          )
        else if (stage == 'removing')
          const SizedBox.shrink()
        else if (downloading) ...[
          Semantics(
            label: 'Model download progress',
            value: progress == null
                ? 'Preparing download'
                : '${(progress * 100).floor()} percent',
            child: LinearProgressIndicator(value: progress),
          ),
          const SizedBox(height: 8),
          Text(
            stageText ??
                (progress == null
                    ? 'Preparing download...'
                    : 'Downloading: ${(progress * 100).floor()}%'),
          ),
          TextButton(
            onPressed: _busy ? null : () => _perform(_service.cancelDownload),
            child: const Text('Cancel download'),
          ),
        ] else if (installed) ...[
          const Text('Model ready on this device.'),
          if (!widget.compact)
            TextButton(
              onPressed: _busy ? null : _remove,
              child: const Text('Remove model'),
            ),
        ] else ...[
          const Text(
            'The optional model needs 1.2 GB of free space and enough memory to run. Questions stay on this phone. You can read the recipe without downloading it.',
          ),
          FilledButton(
            onPressed: _busy ? null : () => _perform(_service.download),
            child: const Text('Download 1.12 GB'),
          ),
        ],
        if (stageText != null && !downloading)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Semantics(liveRegion: true, child: Text(stageText)),
          ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Semantics(liveRegion: true, child: Text(_error!)),
          ),
        if (_error != null)
          TextButton(
            onPressed: () {
              setState(() => _error = null);
              _refresh();
            },
            child: const Text('Retry'),
          ),
      ],
    );
    return widget.compact ? contents : AppPanel(child: contents);
  }
}
