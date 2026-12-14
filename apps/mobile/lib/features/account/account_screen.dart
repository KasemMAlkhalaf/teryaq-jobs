import 'package:flutter/material.dart';

import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';
import '../freelance/freelance_screens.dart';
import '../jobs/company_screens.dart';
import '../jobs/jobs_screens.dart';
import 'notifications_screen.dart';
import 'profile_edit_screen.dart';
import 'public_profile_screen.dart';

class AccountScreen extends StatelessWidget {
  const AccountScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final s = SessionScope.of(context);
    final user = s.user ?? {};
    void push(Widget w) => Navigator.push(context, MaterialPageRoute(builder: (_) => w));
    return Scaffold(
      appBar: AppBar(title: const Text('حسابي')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
        children: [
          BrandHero(
            child: Row(children: [
              Avatar(name: '${user['name']}', size: 56),
              const SizedBox(width: 14),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${user['name']}', style: const TextStyle(color: Colors.white, fontSize: 18, fontWeight: FontWeight.w800)),
                  Text('${user['phone']}', textDirection: TextDirection.ltr, style: TextStyle(color: Colors.white.withValues(alpha: .85))),
                ]),
              ),
            ]),
          ),
          const SectionHeader('ملفي'),
          _Group([
            _Item(Icons.edit_note_rounded, 'تعديل ملفي وسيرتي الذاتية', () => push(const ProfileEditScreen())),
            _Item(Icons.visibility_rounded, 'شوف ملفي متل ما بيشوفو الناس', () => push(PublicProfileScreen(userId: user['id'] as int))),
            _Item(Icons.notifications_rounded, 'الإشعارات', () => push(const NotificationsScreen())),
          ]),
          const SectionHeader('الوظائف'),
          _Group([
            _Item(Icons.send_rounded, 'طلبات التوظيف تبعي', () => push(const MyApplicationsScreen())),
            _Item(Icons.bookmarks_rounded, 'الوظائف المحفوظة', () => push(const SavedJobsScreen())),
            _Item(Icons.apartment_rounded, 'شركاتي (للتوظيف)', () => push(const MyCompaniesScreen())),
          ]),
          const SectionHeader('الفريلانس'),
          _Group([_Item(Icons.account_balance_wallet_rounded, 'مستحقاتي من المشاريع', () => push(const PayoutsScreen()))]),
          const SizedBox(height: 20),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(foregroundColor: BrandColors.danger),
            icon: const Icon(Icons.logout_rounded),
            label: const Text('تسجيل الخروج'),
            onPressed: () async {
              if (await confirm(context, 'تطلع من حسابك؟', ok: 'خروج', danger: true)) s.signOut();
            },
          ),
        ],
      ),
    );
  }
}

class _Group extends StatelessWidget {
  const _Group(this.items);

  final List<_Item> items;

  @override
  Widget build(BuildContext context) => Card(
    child: Column(children: [
      for (var i = 0; i < items.length; i++) ...[
        if (i > 0) const Divider(indent: 56),
        ListTile(
          leading: Icon(items[i].icon),
          title: Text(items[i].title),
          trailing: const Icon(Icons.chevron_left_rounded),
          onTap: items[i].onTap,
        ),
      ],
    ]),
  );
}

class _Item {
  const _Item(this.icon, this.title, this.onTap);

  final IconData icon;
  final String title;
  final VoidCallback onTap;
}
