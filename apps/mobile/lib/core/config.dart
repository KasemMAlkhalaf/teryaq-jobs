import 'package:flutter/foundation.dart';

/// Where the app finds the Teryaq Jobs API.
///
/// `--dart-define=API_URL=...` wins. Otherwise the Android emulator reaches
/// the host computer at 10.0.2.2, and web uses 127.0.0.1.
String apiBaseUrl() {
  const fromEnv = String.fromEnvironment('API_URL');
  if (fromEnv.isNotEmpty) return fromEnv;
  if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
    return 'http://10.0.2.2:8300/api';
  }
  return 'http://127.0.0.1:8300/api';
}

/// The public demo shows the demo accounts on the sign-in screen.
const demoBuild = bool.fromEnvironment('DEMO');
