import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';
import '../account/account_screen.dart';
import '../account/notifications_screen.dart';
import '../account/profile_edit_screen.dart';
import '../freelance/freelance_screens.dart';
import '../jobs/job_widgets.dart';
import '../jobs/jobs_screens.dart';
import '../trades/trades_screens.dart';

class Shell extends StatefulWidget {
  const Shell({super.key});

  @override
  State<Shell> createState() => ShellState();
}

class ShellState extends State<Shell> {
  int tab = 0;
  int unread = 0;
  Timer? _poll;

  @override
  void initState() {
    super.initState();
    _checkUnread();
    _poll = Timer.periodic(const Duration(seconds: 60), (_) => _checkUnread());
    SessionScope.read(context).loadCatalog().catchError((_) => Catalog([], []));
  }

  @override
  void dispose() {
    _poll?.cancel();
    super.dispose();
  }

  Future<void> _checkUnread() async {
    try {
      final r = await SessionScope.read(context).api.get('notifications/unread');
      if (mounted) setState(() => unread = r['unread'] as int);
    } catch (_) {}
  }

  void go(int i) => setState(() => tab = i);

  Future<void> openNotifications() async {
    await Navigator.push(context, MaterialPageRoute(builder: (_) => const NotificationsScreen()));
    _checkUnread();
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      HomeScreen(shell: this),
      const JobsScreen(),
      const TradesScreen(),
      const FreelanceScreen(),
      const AccountScreen(),
    ];
    return Scaffold(
      body: IndexedStack(index: tab, children: pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: go,
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home_rounded), label: 'الرئيسية'),
          NavigationDestination(icon: Icon(Icons.work_outline_rounded), selectedIcon: Icon(Icons.work_rounded), label: 'وظائف'),
          NavigationDestination(icon: Icon(Icons.handyman_outlined), selectedIcon: Icon(Icons.handyman_rounded), label: 'حرفيين'),
          NavigationDestination(icon: Icon(Icons.laptop_mac_outlined), selectedIcon: Icon(Icons.laptop_mac_rounded), label: 'فريلانس'),
          NavigationDestination(icon: Icon(Icons.person_outline_rounded), selectedIcon: Icon(Icons.person_rounded), label: 'حسابي'),
        ],
      ),
    );
  }
}

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key, required this.shell});

  final ShellState shell;

  @override
  Widget build(BuildContext context) {
    final s = SessionScope.of(context);
    final first = '${s.user?['name'] ?? ''}'.split(' ').first;
    return Scaffold(
      appBar: AppBar(
        centerTitle: false,
        title: const Row(children: [BrandMark(size: 30), SizedBox(width: 8), Text('ترياق جوب')]),
        actions: [
          IconButton(
            tooltip: 'الإشعارات',
            onPressed: shell.openNotifications,
            icon: Badge(isLabelVisible: shell.unread > 0, label: Text('${shell.unread}'), child: const Icon(Icons.notifications_rounded)),
          ),
        ],
      ),
      body: Loader<Map<String, dynamic>>(
        load: () async {
          final r = await Future.wait([s.api.get('profile'), s.api.get('jobs/recommended')]);
          return {'profile': r[0], 'recommended': r[1]};
        },
        builder: (context, data, reload) {
          final profile = data['profile'] as Map<String, dynamic>;
          final jobs = ((data['recommended'] as Map)['results'] as List).cast<Map<String, dynamic>>();
          final completeness = profile['completeness'] as int;
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
            children: [
              BrandHero(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('أهلين $first', style: const TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.w800)),
                    const SizedBox(height: 4),
                    Text('شو بدك تعمل اليوم؟', style: TextStyle(color: Colors.white.withValues(alpha: .85))),
                  ],
                ),
              ),
              const SizedBox(height: 14),
              Row(children: [
                Expanded(child: _Section(Icons.work_rounded, 'وظائف', 'دوّر على شغل', BrandColors.jobs, BrandColors.jobsBg, () => shell.go(1))),
                const SizedBox(width: 10),
                Expanded(child: _Section(Icons.handyman_rounded, 'حرفيين', 'سبّاك، كهربجي…', BrandColors.trades, BrandColors.tradesBg, () => shell.go(2))),
                const SizedBox(width: 10),
                Expanded(child: _Section(Icons.laptop_mac_rounded, 'فريلانس', 'مشاريع عن بعد', BrandColors.freelance, BrandColors.freelanceBg, () => shell.go(3))),
              ]),
              if (completeness < 75) ...[
                const SizedBox(height: 14),
                Panel(
                  onTap: () async {
                    await Navigator.push(context, MaterialPageRoute(builder: (_) => const ProfileEditScreen()));
                    reload();
                  },
                  child: Row(children: [
                    SizedBox(
                      width: 52,
                      height: 52,
                      child: Stack(alignment: Alignment.center, children: [
                        CircularProgressIndicator(value: completeness / 100, strokeWidth: 5, backgroundColor: BrandColors.mint),
                        Text('$completeness%', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 12)),
                      ]),
                    ),
                    const SizedBox(width: 14),
                    const Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('كمّل ملفك', style: TextStyle(fontWeight: FontWeight.w800)),
                        Text('الملف الكامل بيطلع أول عند الشركات والزباين.', style: TextStyle(color: BrandColors.textMuted, fontSize: 13)),
                      ]),
                    ),
                    const Icon(Icons.chevron_left_rounded),
                  ]),
                ),
              ],
              SectionHeader('وظائف مناسبة إلك', action: 'كل الوظائف', onAction: () => shell.go(1)),
              if (jobs.isEmpty)
                const Panel(
                  child: Text('حدّد مجالاتك ومهاراتك بملفك لنقترحلك وظائف.', style: TextStyle(color: BrandColors.textMuted)),
                )
              else
                for (final j in jobs.take(5)) ...[JobCard(job: j, onChanged: reload), const SizedBox(height: 10)],
            ],
          );
        },
      ),
    );
  }
}

class _Section extends StatelessWidget {
  const _Section(this.icon, this.title, this.sub, this.color, this.bg, this.onTap);

  final IconData icon;
  final String title, sub;
  final Color color, bg;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) => Panel(
    onTap: onTap,
    padding: const EdgeInsets.all(12),
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      IconTile(icon, size: 42, color: color, background: bg),
      const SizedBox(height: 10),
      Text(title, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
      Text(sub, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: BrandColors.textMuted, fontSize: 11.5)),
    ]),
  );
}
