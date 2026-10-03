import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';

import '../models/app_release.dart';

Future<void> downloadVerifiedApk(
  Dio dio,
  AppRelease release,
  String path,
  void Function(int, int) onProgress,
  CancelToken cancelToken,
) async {
  final file = File(path);
  try {
    var url = release.apkUrl;
    Response<ResponseBody>? response;
    for (var redirects = 0; redirects <= 5; redirects++) {
      response = await dio.get<ResponseBody>(
        url.toString(),
        cancelToken: cancelToken,
        options: Options(
          responseType: ResponseType.stream,
          followRedirects: false,
          validateStatus: (code) =>
              code == 200 || const [301, 302, 303, 307, 308].contains(code),
          receiveTimeout: const Duration(seconds: 30),
        ),
      );
      if (response.statusCode == 200) break;
      final location = response.headers.value('location');
      await response.data!.stream.drain<void>();
      if (location == null) {
        throw const FormatException('Missing release redirect.');
      }
      url = url.resolve(location);
      if (url.scheme != 'https' ||
          url.userInfo.isNotEmpty ||
          url.port != 443 ||
          !const {
            'github.com',
            'release-assets.githubusercontent.com',
            'objects.githubusercontent.com',
          }.contains(url.host)) {
        throw const FormatException('Unsafe release redirect.');
      }
    }
    if (response?.statusCode != 200) {
      throw const FormatException('Too many release redirects.');
    }
    const maxBytes = 150 * 1024 * 1024;
    final total =
        int.tryParse(response!.headers.value('content-length') ?? '') ?? -1;
    if (total > maxBytes) {
      throw const FormatException('Release download is too large.');
    }
    final sink = file.openWrite();
    var received = 0;
    try {
      await for (final chunk in response.data!.stream) {
        received += chunk.length;
        if (received > maxBytes) {
          throw const FormatException('Release download is too large.');
        }
        sink.add(chunk);
        onProgress(received, total);
      }
      await sink.flush();
    } finally {
      await sink.close();
    }
    if (received == 0 ||
        (total >= 0 && received != total) ||
        (await sha256.bind(file.openRead()).first).toString() !=
            release.sha256) {
      throw const FormatException(
        'The download failed its integrity check. Please retry.',
      );
    }
  } catch (_) {
    cancelToken.cancel('Update download rejected.');
    if (await file.exists()) await file.delete();
    rethrow;
  }
}
