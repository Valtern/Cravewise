import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/app_release.dart';
import 'apk_download_stub.dart'
    if (dart.library.io) 'apk_download_io.dart'
    as apk;

final updateServiceProvider = Provider<UpdateService>((ref) => UpdateService());

class UpdateService {
  UpdateService({Dio? dio})
    : _dio =
          dio ??
          Dio(
            BaseOptions(
              connectTimeout: const Duration(seconds: 8),
              receiveTimeout: const Duration(seconds: 10),
            ),
          );
  final Dio _dio;
  static const _channel = MethodChannel('com.cravewise.cravewise/updates');
  static const manifestUrl = String.fromEnvironment(
    'CRAVEWISE_UPDATE_MANIFEST_URL',
    defaultValue:
        'https://raw.githubusercontent.com/Valtern/Cravewise-Releases/main/latest.json',
  );
  // This Dio instance is independent of account networking and carries no auth material.
  bool get supported =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  Future<InstalledApp> installedApp() async {
    final info = await _channel.invokeMapMethod<String, dynamic>(
      'installedApp',
    );
    return InstalledApp(
      version: info!['version'] as String,
      versionCode: (info['versionCode'] as num).toInt(),
    );
  }

  Future<AppRelease> check() async {
    final url = Uri.tryParse(manifestUrl);
    if (url == null ||
        url.scheme != 'https' ||
        url.host != 'raw.githubusercontent.com' ||
        url.userInfo.isNotEmpty ||
        url.port != 443 ||
        url.hasQuery ||
        url.hasFragment ||
        url.path != '/Valtern/Cravewise-Releases/main/latest.json') {
      throw const FormatException('Invalid update manifest URL.');
    }
    final response = await _dio.get<String>(
      url.toString(),
      options: Options(
        followRedirects: false,
        responseType: ResponseType.plain,
      ),
    );
    // GitHub raw content uses text/plain even for JSON files.
    final data = jsonDecode(response.data ?? '');
    if (data is! Map<String, dynamic>) {
      throw const FormatException('Invalid release metadata.');
    }
    return AppRelease.fromJson(data);
  }

  Future<String> download(
    AppRelease release,
    void Function(int, int) progress,
    CancelToken cancelToken,
  ) async {
    final path = await _channel.invokeMethod<String>('downloadPath');
    if (path == null) {
      throw const FormatException('Update cache is unavailable.');
    }
    await apk.downloadVerifiedApk(_dio, release, path, progress, cancelToken);
    return path;
  }

  Future<bool> install(String path, AppRelease release) async =>
      await _channel.invokeMethod<bool>('install', {
        'path': path,
        'versionCode': release.versionCode,
        'sha256': release.sha256,
      }) ??
      false;
}
