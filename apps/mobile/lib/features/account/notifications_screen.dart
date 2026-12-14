import 'package:flutter/material.dart';

import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/common.dart';
import '../freelance/freelance_screens.dart';
import '../jobs/jobs_screens.dart';
import '../trades/trades_screens.dart';

class NotificationsScreen extends StatefulWidget {
  const NotificationsScreen({super.key});

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  @override
  void initState() {
    super.initState();
    // Opening the list counts as reading it.
    SessionScope.read(context).api.post('notifications/read').catchError((_) => null);
  }

  static IconData _icon(String kind) => switch (kind) {
    'job_alert' => Icons.work_rounded,
    'new_application' || 'application_status' => Icons.assignment_ind_rounded,
    'new_service_request' || 'new_quote' || 'quote_accepted' || 'quote_rejected' => Icons.handyman_rounded,
    'work_started' || 'work_done' || 'request_cancelled' => Icons.build_circle_rounded,
    'new_review' => Icons.star_rounded,
    _ when kind.startsWith('milestone') => Icons.account_balance_wallet_rounded,
    _ => Icons.laptop_mac_rounded,
  };

  void _open(Map<String, dynamic> n) {
    final id = n['target_id'] as int?;
    if (id == null) return;
    final Widget? page = switch (n['target_type']) {
      'job' => JobDetailScreen(id: id),
      'application' => const MyApplicationsScreen(),
      'request' => RequestDetailScreen(id: id),
      'project' => ProjectDetailScreen(id: id),
      _ => null,
    };
    if (n['kind'] == 'new_application') {
      // Company side: the job page has the applicants button.
      return;
    }
    if (page != null) Navigator.push(context, MaterialPageRoute(builder: (_) => page));
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('الإشعارات')),
    body: PagedList(
      path: 'notifications',
      empty: const EmptyState(icon: Icons.notifications_none_rounded, title: 'ما في إشعارات'),
      itemBuilder: (c, n, reload) => Card(
        color: n['is_read'] == true ? null : BrandColors.mint,
        child: ListTile(
          leading: Icon(_icon('${n['kind']}')),
          title: Text('${n['title']}'),
          subtitle: Text([if ('${n['body']}'.isNotEmpty) '${n['body']}', ago(n['created_at'])].join('\n')),
          isThreeLine: '${n['body']}'.isNotEmpty,
          onTap: () => _open(n),
        ),
      ),
    ),
  );
}
