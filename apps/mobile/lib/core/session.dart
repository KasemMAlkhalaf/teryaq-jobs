import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'api.dart';

/// Reference data loaded once: governorates with cities, categories.
class Catalog {
  Catalog(this.governorates, this.categories);

  final List<Map<String, dynamic>> governorates;
  final List<Map<String, dynamic>> categories;

  List<Map<String, dynamic>> ofKind(String kind) => categories.where((c) => c['kind'] == kind).toList();

  /// Every city as {id, name, governorate} for pickers.
  List<Map<String, dynamic>> get cities => [
    for (final g in governorates)
      for (final c in (g['cities'] as List).cast<Map<String, dynamic>>()) {...c, 'governorate': g['name'], 'governorate_id': g['id']},
  ];
}

/// Who is signed in, the API client, and the catalog. Lives above the app.
class Session extends ChangeNotifier {
  Session({Api? api, FlutterSecureStorage? storage}) : api = api ?? Api(), _storage = storage ?? const FlutterSecureStorage() {
    this.api.onUnauthorized = () {
      if (user != null) signOut(remote: false);
    };
  }

  static const _tokenKey = 'jobs_token';

  final Api api;
  final FlutterSecureStorage _storage;
  Map<String, dynamic>? user;
  Catalog? catalog;
  bool ready = false;

  bool get signedIn => user != null;

  Future<void> load() async {
    try {
      final token = await _storage.read(key: _tokenKey);
      if (token != null) {
        api.token = token;
        user = (await api.get('auth/me')) as Map<String, dynamic>;
      }
    } catch (_) {
      // Offline or the token expired: show the sign-in screen.
      api.token = null;
      user = null;
    }
    ready = true;
    notifyListeners();
  }

  Future<Catalog> loadCatalog() async {
    if (catalog != null) return catalog!;
    final results = await Future.wait([api.get('locations'), api.get('categories')]);
    catalog = Catalog((results[0] as List).cast<Map<String, dynamic>>(), (results[1] as List).cast<Map<String, dynamic>>());
    return catalog!;
  }

  Future<void> _start(Map<String, dynamic> data) async {
    api.token = data['token'] as String;
    user = data['user'] as Map<String, dynamic>;
    await _storage.write(key: _tokenKey, value: api.token);
    notifyListeners();
  }

  Future<void> signIn(String phone, String password) async =>
      _start(await api.post('auth/login', {'phone': phone, 'password': password}) as Map<String, dynamic>);

  Future<void> register(String name, String phone, String password) async =>
      _start(await api.post('auth/register', {'name': name, 'phone': phone, 'password': password}) as Map<String, dynamic>);

  Future<void> signOut({bool remote = true}) async {
    if (remote) {
      try {
        await api.post('auth/logout');
      } catch (_) {}
    }
    api.token = null;
    user = null;
    await _storage.delete(key: _tokenKey);
    notifyListeners();
  }

  void updateUser(Map<String, dynamic> u) {
    user = u;
    notifyListeners();
  }
}

/// `SessionScope.of(context)` from anywhere below the app.
class SessionScope extends InheritedNotifier<Session> {
  const SessionScope({super.key, required Session session, required super.child}) : super(notifier: session);

  static Session of(BuildContext context) => context.dependOnInheritedWidgetOfExactType<SessionScope>()!.notifier!;

  /// Without listening (in callbacks).
  static Session read(BuildContext context) => context.getInheritedWidgetOfExactType<SessionScope>()!.notifier!;
}
