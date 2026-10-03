class AppRelease {
  const AppRelease({
    required this.version,
    required this.versionCode,
    required this.apkUrl,
    required this.sha256,
    required this.releaseNotes,
  });
  final String version;
  final int versionCode;
  final Uri apkUrl;
  final String sha256;
  final List<String> releaseNotes;

  factory AppRelease.fromJson(Map<String, dynamic> data) {
    final version = data['version'];
    final code = data['versionCode'];
    final hash = data['sha256'];
    final rawUrl = data['apkUrl'];
    final notes = data['releaseNotes'];
    if (version is! String ||
        !RegExp(r'^\d+\.\d+\.\d+(?:-[A-Za-z0-9.-]+)?$').hasMatch(version) ||
        version.length > 40 ||
        code is! int ||
        code <= 0 ||
        code > 2100000000 ||
        hash is! String ||
        !RegExp(r'^[a-fA-F0-9]{64}$').hasMatch(hash) ||
        rawUrl is! String ||
        notes is! List ||
        notes.length > 10 ||
        notes.any((n) => n is! String || n.trim().isEmpty || n.length > 240)) {
      throw const FormatException('Invalid release metadata.');
    }
    final url = Uri.tryParse(rawUrl);
    if (url == null ||
        url.scheme != 'https' ||
        url.host != 'github.com' ||
        url.userInfo.isNotEmpty ||
        url.port != 443 ||
        url.hasQuery ||
        url.hasFragment ||
        url.path !=
            '/Valtern/Cravewise-Releases/releases/download/v$version/cravewise-v$version.apk') {
      throw const FormatException('Invalid release download URL.');
    }
    return AppRelease(
      version: version,
      versionCode: code,
      apkUrl: url,
      sha256: hash.toLowerCase(),
      releaseNotes: List<String>.unmodifiable(notes.cast<String>()),
    );
  }
}

class InstalledApp {
  const InstalledApp({required this.version, required this.versionCode});
  final String version;
  final int versionCode;
}
