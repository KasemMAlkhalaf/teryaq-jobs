// Renders the main screens against a running local API (demo data) and
// saves them as PNGs in test/goldens/ to look at:
//
//   cd backend && manage.py seed_demo && manage.py runserver 127.0.0.1:8300
//   flutter test test/screens_test.dart --update-goldens
//
// Skipped when the API isn't running. Fails on any layout overflow.
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:teryaq_jobs/core/api.dart';
import 'package:teryaq_jobs/core/session.dart';
import 'package:teryaq_jobs/core/theme.dart';
import 'package:teryaq_jobs/features/account/account_screen.dart';
import 'package:teryaq_jobs/features/account/profile_edit_screen.dart';
import 'package:teryaq_jobs/features/account/public_profile_screen.dart';
import 'package:teryaq_jobs/features/auth/auth_screens.dart';
import 'package:teryaq_jobs/features/freelance/freelance_screens.dart';
import 'package:teryaq_jobs/features/home/shell.dart';
import 'package:teryaq_jobs/features/jobs/company_screens.dart';
import 'package:teryaq_jobs/features/jobs/jobs_screens.dart';
import 'package:teryaq_jobs/features/trades/trades_screens.dart';

const base = 'http://127.0.0.1:8300/api';

class MemoryStorage extends FlutterSecureStorage {
  const MemoryStorage();
  static final _data = <String, String>{};

  @override
  Future<String?> read({required String key, AppleOptions? iOptions, AndroidOptions? aOptions, LinuxOptions? lOptions,
          WebOptions? webOptions, AppleOptions? mOptions, WindowsOptions? wOptions}) async =>
      _data[key];

  @override
  Future<void> write({required String key, required String? value, AppleOptions? iOptions, AndroidOptions? aOptions,
      LinuxOptions? lOptions, WebOptions? webOptions, AppleOptions? mOptions, WindowsOptions? wOptions}) async {
    if (value != null) _data[key] = value;
  }

  @override
  Future<void> delete({required String key, AppleOptions? iOptions, AndroidOptions? aOptions, LinuxOptions? lOptions,
      WebOptions? webOptions, AppleOptions? mOptions, WindowsOptions? wOptions}) async =>
      _data.remove(key);
}

Future<void> loadFonts() async {
  final cairo = FontLoader('Cairo');
  for (final w in ['400Regular', '600SemiBold', '700Bold', '800ExtraBold']) {
    cairo.addFont(rootBundle.load('assets/fonts/Cairo_$w.ttf'));
  }
  await cairo.load();
  final sdk = Platform.environment['FLUTTER_ROOT'] ?? r'G:\Flutter_sdk\flutter';
  final icons = File('$sdk/bin/cache/artifacts/material_fonts/MaterialIcons-Regular.otf');
  if (icons.existsSync()) {
    final loader = FontLoader('MaterialIcons')..addFont(Future.value(ByteData.sublistView(icons.readAsBytesSync())));
    await loader.load();
  }
}

Future<bool> apiUp() async {
  try {
    final c = HttpClient();
    final r = await (await c.getUrl(Uri.parse('$base/health'))).close();
    return r.statusCode == 200;
  } catch (_) {
    return false;
  }
}

Future<Session> sessionFor(String? phone) async {
  final s = Session(api: Api(base: base), storage: const MemoryStorage());
  if (phone != null) await s.signIn(phone, 'Demo12345');
  s.ready = true;
  await s.loadCatalog();
  return s;
}

Widget app(Session s, Widget home) => SessionScope(
  session: s,
  child: MaterialApp(
    debugShowCheckedModeBanner: false,
    theme: buildTheme(),
    locale: const Locale('ar'),
    supportedLocales: const [Locale('ar')],
    localizationsDelegates: const [GlobalMaterialLocalizations.delegate, GlobalWidgetsLocalizations.delegate, GlobalCupertinoLocalizations.delegate],
    home: home,
  ),
);

Future<void> settle(WidgetTester t) async {
  for (var i = 0; i < 6; i++) {
    await t.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 250)));
    await t.pump(const Duration(milliseconds: 100));
  }
}

Future<void> shot(WidgetTester t, Session s, String name, Widget home, {Future<void> Function()? then}) async {
  // A fresh client per screen, so no socket is shared across screens either.
  final own = Session(api: Api(base: base)..token = s.api.token, storage: const MemoryStorage())
    ..user = s.user
    ..catalog = s.catalog
    ..ready = true;
  s = own;
  await t.pumpWidget(app(s, home));
  await settle(t);
  if (then != null) {
    await then();
    await settle(t);
  }
  await expectLater(find.byType(MaterialApp), matchesGoldenFile('goldens/$name.png'));
}

/// A separate client for setup calls: the screens' own client lives in the
/// test's fake-async zone, and sharing its pooled sockets stalls requests.
Api fresh(Session s) => Api(base: base)..token = s.api.token;

Future<int> firstId(Session s, String path, [Map<String, dynamic>? q]) async {
  final data = await fresh(s).get(path, q);
  final list = data is Map ? data['results'] as List : data as List;
  return list.first['id'] as int;
}

void main() {
  late bool up;
  setUpAll(() async {
    HttpOverrides.global = null; // talk to the real local API
    await loadFonts();
    up = await apiUp();
  });

  testWidgets('screens', (t) async {
    if (!up) {
      markTestSkipped('API not running on 127.0.0.1:8300');
      return;
    }
    t.view.physicalSize = const Size(1080, 2280);
    t.view.devicePixelRatio = 2.75;
    addTearDown(t.view.reset);

    late Session out, seeker, owner, pro, designer;
    await t.runAsync(() async {
      out = await sessionFor(null);
      seeker = await sessionFor('0999000002');
      owner = await sessionFor('0999000007');
      pro = await sessionFor('0999000004');
      designer = await sessionFor('0999000006');
    });

    await shot(t, out, '01_welcome', const WelcomeScreen());
    await shot(t, seeker, '02_home', const Shell());
    await shot(t, seeker, '03_jobs', const JobsScreen());
    final jobId = (await t.runAsync(() => firstId(seeker, 'jobs')))!;
    await shot(t, seeker, '04_job_detail', JobDetailScreen(id: jobId));
    await shot(t, seeker, '05_trades', const TradesScreen());
    final reqId = (await t.runAsync(() => firstId(seeker, 'requests')))!;
    await shot(t, seeker, '06_request_customer', RequestDetailScreen(id: reqId));
    await shot(t, pro, '07_request_pro', RequestDetailScreen(id: reqId));
    await shot(t, seeker, '08_freelance', const FreelanceScreen());
    await shot(t, seeker, '09_account', const AccountScreen());
    await shot(t, seeker, '10_profile_edit', const ProfileEditScreen());
    await shot(t, seeker, '11_public_pro', PublicProfileScreen(userId: pro.user!['id'] as int));
    await shot(t, seeker, '12_my_applications', const MyApplicationsScreen());

    final companies = (await t.runAsync(() => fresh(owner).get('companies/mine')))! as List;
    final company = (companies.first as Map<String, dynamic>);
    await shot(t, owner, '13_company_manage', CompanyManageScreen(company: company));
    final job = (await t.runAsync(() => fresh(owner).get('jobs/manage', {'company': company['id']})))! as Map;
    final withApps = (job['results'] as List).cast<Map<String, dynamic>>().firstWhere((j) => (j['applications_count'] as int) > 0);
    await shot(t, owner, '14_applicants', ApplicantsScreen(job: withApps));
    await shot(t, owner, '15_job_form', JobFormScreen(company: company));
    final projectId = (await t.runAsync(() => firstId(owner, 'projects/mine')))!;
    await shot(t, owner, '16_project_client', ProjectDetailScreen(id: projectId));
    await shot(t, designer, '17_project_freelancer', ProjectDetailScreen(id: projectId));
    await shot(t, owner, '18_new_request', const NewRequestScreen());
    // Let the request timeouts of the last screens run out.
    await t.pumpWidget(const SizedBox());
    await t.pump(const Duration(seconds: 30));
  });
}
