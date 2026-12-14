import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart' show SectionHeader;
import '../../widgets/common.dart';
import '../account/profile_edit_screen.dart';
import 'company_screens.dart';
import 'job_widgets.dart';

/// Search open jobs with filters.
class JobsScreen extends StatefulWidget {
  const JobsScreen({super.key});

  @override
  State<JobsScreen> createState() => _JobsScreenState();
}

class _JobsScreenState extends State<JobsScreen> {
  final _q = TextEditingController();
  Timer? _debounce;
  final Map<String, dynamic> _filters = {};
  final Map<String, String> _labels = {};

  void _search(String v) {
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 450), () => setState(() {}));
  }

  Future<void> _pick(String key, String title, List<Map<String, dynamic>> items) async {
    final r = await pickFrom(context, title, [
      {'id': null, 'name': 'الكل'},
      ...items,
    ]);
    if (r == null) return;
    setState(() {
      if (r['id'] == null) {
        _filters.remove(key);
        _labels.remove(key);
      } else {
        _filters[key] = r['id'];
        _labels[key] = '${r['name']}';
      }
    });
  }

  Widget _chip(String key, String title, List<Map<String, dynamic>> items) => FilterChip(
    label: Text(_labels[key] ?? title),
    selected: _filters.containsKey(key),
    onSelected: (_) => _pick(key, title, items),
  );

  @override
  Widget build(BuildContext context) {
    final catalog = SessionScope.of(context).catalog;
    final govs = catalog?.governorates ?? [];
    final cats = catalog?.ofKind('job') ?? [];
    return Scaffold(
      appBar: AppBar(
        title: const Text('الوظائف'),
        actions: [
          IconButton(
            tooltip: 'المحفوظة',
            icon: const Icon(Icons.bookmarks_rounded),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SavedJobsScreen())),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
            child: TextField(
              controller: _q,
              onChanged: _search,
              decoration: const InputDecoration(hintText: 'مسمى، شركة، مهارة…', prefixIcon: Icon(Icons.search_rounded)),
            ),
          ),
          SizedBox(
            height: 44,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 16),
              children: [
                _chip('governorate', 'المحافظة', govs),
                const SizedBox(width: 6),
                _chip('category', 'المجال', cats),
                const SizedBox(width: 6),
                _chip('type', 'الدوام', const [
                  {'id': 'full_time', 'name': 'دوام كامل'},
                  {'id': 'part_time', 'name': 'دوام جزئي'},
                  {'id': 'contract', 'name': 'عقد مؤقت'},
                  {'id': 'internship', 'name': 'تدريب'},
                ]),
                const SizedBox(width: 6),
                _chip('workplace', 'المكان', const [
                  {'id': 'onsite', 'name': 'بالمكتب'},
                  {'id': 'remote', 'name': 'عن بعد'},
                  {'id': 'hybrid', 'name': 'مختلط'},
                ]),
                const SizedBox(width: 6),
                _chip('level', 'الخبرة', const [
                  {'id': 'none', 'name': 'بلا خبرة'},
                  {'id': 'junior', 'name': 'مبتدئ'},
                  {'id': 'mid', 'name': 'متوسط'},
                  {'id': 'senior', 'name': 'خبير'},
                ]),
              ],
            ),
          ),
          Expanded(
            child: PagedList(
              path: 'jobs',
              query: {..._filters, 'q': _q.text.trim()},
              itemBuilder: (c, j, reload) => JobCard(job: j, onChanged: reload),
              empty: const EmptyState(icon: Icons.search_off_rounded, title: 'ما في وظائف بهالبحث', body: 'جرّب كلمات تانية أو شيل الفلاتر.'),
            ),
          ),
        ],
      ),
    );
  }
}

class JobDetailScreen extends StatefulWidget {
  const JobDetailScreen({super.key, required this.id});

  final int id;

  @override
  State<JobDetailScreen> createState() => _JobDetailScreenState();
}

class _JobDetailScreenState extends State<JobDetailScreen> {
  int _version = 0;

  void _reload() => setState(() => _version++);

  Future<void> _apply(Map<String, dynamic> job) async {
    final api = SessionScope.read(context).api;
    final letter = TextEditingController();
    final sent = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text('قدّم على ${job['title']}', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
            const SizedBox(height: 6),
            const Text('الشركة رح تشوف ملفك وسيرتك الذاتية.', style: TextStyle(color: BrandColors.textMuted)),
            const SizedBox(height: 14),
            TextField(
              controller: letter,
              maxLines: 5,
              maxLength: 3000,
              decoration: const InputDecoration(labelText: 'رسالة للشركة (اختياري)', alignLabelWithHint: true),
            ),
            const SizedBox(height: 8),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('إرسال الطلب')),
          ],
        ),
      ),
    );
    if (sent != true || !mounted) return;
    try {
      await api.post('jobs/${job['id']}/apply', {'cover_letter': letter.text.trim()});
      if (mounted) toast(context, 'وصل طلبك للشركة. بالتوفيق!');
      _reload();
    } on ApiError catch (e) {
      if (!mounted) return;
      if (e.code == 'profile_incomplete') {
        final go = await confirm(context, 'كمّل ملفك أول', body: e.message, ok: 'عدّل ملفي');
        if (go && mounted) await Navigator.push(context, MaterialPageRoute(builder: (_) => const ProfileEditScreen()));
      } else {
        toastError(context, e);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('الوظيفة')),
      body: Loader<Map<String, dynamic>>(
        key: ValueKey(_version),
        load: () async => (await api.get('jobs/${widget.id}')) as Map<String, dynamic>,
        builder: (context, job, reload) {
          final company = job['company'] as Map<String, dynamic>;
          final mine = job['my_application'] as Map<String, dynamic>?;
          final member = job.containsKey('applications_count');
          final skills = (job['skills'] as List).cast<String>();
          return Stack(
            children: [
              ListView(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 120),
                children: [
                  Panel(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Row(children: [
                        CompanyLogo(company: company, size: 56),
                        const SizedBox(width: 12),
                        Expanded(
                          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                            Text('${job['title']}', style: const TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
                            InkWell(
                              onTap: () => Navigator.push(
                                  context, MaterialPageRoute(builder: (_) => CompanyPublicScreen(id: company['id'] as int))),
                              child: Row(children: [
                                Text('${company['name']}', style: const TextStyle(color: BrandColors.primary, fontWeight: FontWeight.w700)),
                                if (company['is_verified'] == true)
                                  const Padding(
                                    padding: EdgeInsetsDirectional.only(start: 4),
                                    child: Icon(Icons.verified_rounded, size: 16, color: BrandColors.freelance),
                                  ),
                              ]),
                            ),
                          ]),
                        ),
                        IconButton(
                          tooltip: job['is_saved'] == true ? 'شيل من المحفوظة' : 'احفظ',
                          icon: Icon(job['is_saved'] == true ? Icons.bookmark_rounded : Icons.bookmark_border_rounded, color: BrandColors.jobs),
                          onPressed: () async {
                            await busy(context, () => job['is_saved'] == true
                                ? api.delete('jobs/${job['id']}/save')
                                : api.post('jobs/${job['id']}/save'));
                            reload();
                          },
                        ),
                      ]),
                      const Divider(height: 24),
                      InfoRow(Icons.payments_rounded, salaryRange(job['salary_min'] as num?, job['salary_max'] as num?, '${job['currency']}')),
                      InfoRow(Icons.schedule_rounded, '${job['employment_type_label']} · ${job['workplace_label']}'),
                      InfoRow(Icons.trending_up_rounded, 'الخبرة: ${job['level_label']}'),
                      if (job['city'] != null) InfoRow(Icons.place_rounded, '${job['city']['name']} — ${job['city']['governorate']}'),
                      InfoRow(Icons.category_rounded, '${job['category']['name']}'),
                      if (job['deadline'] != null) InfoRow(Icons.event_rounded, 'آخر موعد: ${dateOnly(job['deadline'])}'),
                      InfoRow(Icons.visibility_rounded, 'نُشرت ${ago(job['published_at'])} · ${job['views']} مشاهدة'),
                    ]),
                  ),
                  const SectionHeader('الوصف'),
                  Panel(child: Text('${job['description']}', style: const TextStyle(height: 1.7))),
                  if ('${job['requirements']}'.isNotEmpty) ...[
                    const SectionHeader('المتطلبات'),
                    Panel(child: Text('${job['requirements']}', style: const TextStyle(height: 1.7))),
                  ],
                  if (skills.isNotEmpty) ...[
                    const SectionHeader('المهارات'),
                    Wrap(spacing: 6, runSpacing: 6, children: [for (final s in skills) Chip(label: Text(s))]),
                  ],
                ],
              ),
              Positioned(
                left: 16,
                right: 16,
                bottom: 16,
                child: SafeArea(
                  child: member
                      ? FilledButton.icon(
                          icon: const Icon(Icons.groups_rounded),
                          label: Text('المتقدّمين (${job['applications_count']})'),
                          onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ApplicantsScreen(job: job))),
                        )
                      : mine != null
                          ? Panel(
                              child: Row(children: [
                                const Icon(Icons.check_circle_rounded, color: BrandColors.incoming),
                                const SizedBox(width: 8),
                                const Expanded(child: Text('قدّمت على هالوظيفة', style: TextStyle(fontWeight: FontWeight.w700))),
                                statusPill('${mine['status']}', '${mine['status_label']}'),
                              ]),
                            )
                          : FilledButton(
                              onPressed: job['is_accepting'] == true ? () => _apply(job) : null,
                              child: Text(job['is_accepting'] == true ? 'قدّم هلق' : 'الوظيفة ما عاد تستقبل طلبات'),
                            ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}

class SavedJobsScreen extends StatelessWidget {
  const SavedJobsScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('الوظائف المحفوظة')),
    body: PagedList(
      path: 'jobs/saved',
      itemBuilder: (c, j, reload) => JobCard(job: j, onChanged: reload),
      empty: const EmptyState(icon: Icons.bookmark_border_rounded, title: 'ما حفظت ولا وظيفة', body: 'اضغط عالعلامة بصفحة الوظيفة لتحفظها هون.'),
    ),
  );
}

class MyApplicationsScreen extends StatelessWidget {
  const MyApplicationsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('طلبات التوظيف تبعي')),
      body: PagedList(
        path: 'applications',
        empty: const EmptyState(icon: Icons.send_rounded, title: 'ما قدّمت على شي لسا', body: 'دوّر بالوظائف وقدّم بضغطة.'),
        itemBuilder: (c, a, reload) {
          final job = a['job'] as Map<String, dynamic>;
          final open = !{'hired', 'rejected', 'withdrawn'}.contains(a['status']);
          return Panel(
            onTap: () => Navigator.push(c, MaterialPageRoute(builder: (_) => JobDetailScreen(id: job['id'] as int))),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                CompanyLogo(company: job['company'] as Map<String, dynamic>, size: 40),
                const SizedBox(width: 10),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${job['title']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                    Text('${job['company']['name']}', style: const TextStyle(color: BrandColors.textMuted)),
                  ]),
                ),
                statusPill('${a['status']}', '${a['status_label']}'),
              ]),
              if (a['interview_at'] != null && a['status'] == 'interview') ...[
                const SizedBox(height: 8),
                InfoRow(Icons.event_available_rounded, 'المقابلة: ${dateTime(a['interview_at'])}'),
              ],
              if ('${a['message']}'.isNotEmpty) ...[
                const SizedBox(height: 6),
                InfoRow(Icons.chat_bubble_outline_rounded, '${a['message']}'),
              ],
              const SizedBox(height: 6),
              Row(children: [
                Expanded(child: Text('قدّمت ${ago(a['created_at'])}', style: const TextStyle(color: BrandColors.textMuted, fontSize: 12))),
                if (open)
                  TextButton(
                    onPressed: () async {
                      if (!await confirm(c, 'تسحب طلبك؟', ok: 'سحب', danger: true)) return;
                      if (!c.mounted) return;
                      await busy(c, () => api.post('applications/${a['id']}/withdraw'), done: 'انسحب الطلب.');
                      reload();
                    },
                    child: const Text('سحب الطلب'),
                  ),
              ]),
            ]),
          );
        },
      ),
    );
  }
}

/// A company's public page with its open jobs.
class CompanyPublicScreen extends StatelessWidget {
  const CompanyPublicScreen({super.key, required this.id});

  final int id;

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('الشركة')),
      body: Loader<Map<String, dynamic>>(
        load: () async => (await api.get('companies/$id')) as Map<String, dynamic>,
        builder: (context, co, reload) => PagedList(
          path: 'jobs',
          query: {'company': id},
          header: Panel(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                CompanyLogo(company: co, size: 60),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Row(children: [
                      Flexible(child: Text('${co['name']}', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800))),
                      if (co['is_verified'] == true)
                        const Padding(
                          padding: EdgeInsetsDirectional.only(start: 4),
                          child: Icon(Icons.verified_rounded, color: BrandColors.freelance, size: 18),
                        ),
                    ]),
                    if (co['category'] != null) Text('${co['category']['name']}', style: const TextStyle(color: BrandColors.textMuted)),
                  ]),
                ),
              ]),
              const SizedBox(height: 10),
              if (co['city'] != null) InfoRow(Icons.place_rounded, '${co['city']['name']} ${co['address'] ?? ''}'),
              if ('${co['size_label']}'.isNotEmpty) InfoRow(Icons.groups_rounded, '${co['size_label']} موظف'),
              if ('${co['about']}'.isNotEmpty) ...[const SizedBox(height: 8), Text('${co['about']}', style: const TextStyle(height: 1.6))],
              const SectionHeader('الوظائف المفتوحة'),
            ]),
          ),
          itemBuilder: (c, j, reload) => JobCard(job: j, onChanged: reload),
          empty: const EmptyState(icon: Icons.work_off_rounded, title: 'ما في وظائف مفتوحة هلق'),
        ),
      ),
    );
  }
}
