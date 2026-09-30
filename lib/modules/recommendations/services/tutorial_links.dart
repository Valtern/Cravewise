import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

Uri youtubeSearchUri(String recipeName) => Uri.https(
  'www.youtube.com',
  '/results',
  {'search_query': '$recipeName recipe tutorial'},
);

// A small launcher boundary keeps automated tests off external apps/network.
final tutorialLauncherProvider = Provider<Future<bool> Function(Uri)>((ref) {
  return (uri) => launchUrl(uri, mode: LaunchMode.externalApplication);
});
