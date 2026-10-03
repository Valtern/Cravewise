import 'package:dio/dio.dart';
import '../models/app_release.dart';

Future<void> downloadVerifiedApk(
  Dio dio,
  AppRelease release,
  String path,
  void Function(int, int) onProgress,
  CancelToken cancelToken,
) async {
  throw UnsupportedError('APK installation is available on Android only.');
}
