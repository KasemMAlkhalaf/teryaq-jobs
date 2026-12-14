import 'package:flutter/material.dart';

import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';

/// Someone's CV and work profile, with their ratings.
class PublicProfileScreen extends StatelessWidget {
  const PublicProfileScreen({super.key, required this.userId});

  final int userId;

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('الملف الشخصي')),
      body: Loader<List>(
        load: () => Future.wait([
          api.get('profiles/$userId'),
          api.get('pros/$userId/reviews'),
          api.get('freelancers/$userId/reviews'),
        ]),
        builder: (context, r, reload) {
          final p = r[0] as Map<String, dynamic>;
          final trade = r[1] as Map<String, dynamic>;
          final free = r[2] as Map<String, dynamic>;
          final cats = (p['categories'] as List).cast<Map<String, dynamic>>();
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
            children: [
              Panel(
                child: Column(children: [
                  Avatar(url: p['photo'], name: '${p['name']}', size: 88),
                  const SizedBox(height: 10),
                  Text('${p['name']}', style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
                  if ('${p['headline']}'.isNotEmpty) Text('${p['headline']}', style: const TextStyle(color: BrandColors.textMuted)),
                  if (p['city'] != null) Text('${p['city']['name']} — ${p['city']['governorate']}', style: const TextStyle(color: BrandColors.textMuted, fontSize: 13)),
                  const SizedBox(height: 10),
                  Wrap(spacing: 6, runSpacing: 6, alignment: WrapAlignment.center, children: [
                    if (p['open_to_work'] == true) const Pill('عم يدوّر على شغل', color: BrandColors.jobs, background: BrandColors.jobsBg),
                    if (p['is_tradesperson'] == true)
                      Pill('حرفي · ${stars(trade['rating'])} · ${trade['done']} شغلة', color: BrandColors.trades, background: BrandColors.tradesBg),
                    if (p['is_freelancer'] == true)
                      Pill('مستقل · ${stars(free['rating'])}${p['hourly_rate'] != null ? ' · ${money(p['hourly_rate'] as num, '${p['rate_currency']}')}/ساعة' : ''}',
                          color: BrandColors.freelance, background: BrandColors.freelanceBg),
                  ]),
                  if (p['phone'] != null) ...[
                    const SizedBox(height: 12),
                    OutlinedButton.icon(icon: const Icon(Icons.call_rounded), label: Text('${p['phone']}'), onPressed: () => call(context, '${p['phone']}')),
                  ],
                ]),
              ),
              if ('${p['bio']}'.isNotEmpty) ...[const SectionHeader('نبذة'), Panel(child: Text('${p['bio']}', style: const TextStyle(height: 1.6)))],
              if (cats.isNotEmpty) ...[
                const SectionHeader('المجالات'),
                Wrap(spacing: 6, runSpacing: 6, children: [for (final c in cats) Chip(label: Text('${c['name']}'))]),
              ],
              if ((p['skills'] as List).isNotEmpty) ...[
                const SectionHeader('المهارات'),
                Wrap(spacing: 6, runSpacing: 6, children: [for (final s in p['skills'] as List) Chip(label: Text('$s'))]),
              ],
              if ((p['experiences'] as List).isNotEmpty) ...[
                const SectionHeader('الخبرات'),
                for (final e in (p['experiences'] as List).cast<Map<String, dynamic>>())
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Panel(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('${e['title']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                        Text('${e['company_name']}', style: const TextStyle(color: BrandColors.primary, fontWeight: FontWeight.w600)),
                        Text('${dateOnly(e['start_date'])} ← ${e['end_date'] == null ? 'لهلق' : dateOnly(e['end_date'])}',
                            style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                        if ('${e['description']}'.isNotEmpty) ...[const SizedBox(height: 6), Text('${e['description']}')],
                      ]),
                    ),
                  ),
              ],
              if ((p['educations'] as List).isNotEmpty) ...[
                const SectionHeader('الدراسة'),
                for (final e in (p['educations'] as List).cast<Map<String, dynamic>>())
                  Card(
                    child: ListTile(
                      leading: const Icon(Icons.school_rounded),
                      title: Text('${e['degree_label']} · ${e['field'] ?? ''}'),
                      subtitle: Text('${e['school']} ${e['end_year'] ?? ''}'),
                    ),
                  ),
              ],
              for (final (title, data, key) in [('تقييمات الحرف', trade, 'category'), ('تقييمات الفريلانس', free, 'project')])
                if ((data['items'] as List).isNotEmpty) ...[
                  SectionHeader(title),
                  for (final rv in (data['items'] as List).cast<Map<String, dynamic>>())
                    Card(
                      child: ListTile(
                        leading: Text('★' * (rv['rating'] as int), style: const TextStyle(color: Color(0xFFF2A900))),
                        title: Text('${rv['comment']}'.isEmpty ? '—' : '${rv['comment']}'),
                        subtitle: Text('${rv[key]} · ${ago(rv['created_at'])}'),
                      ),
                    ),
                ],
            ],
          );
        },
      ),
    );
  }
}
