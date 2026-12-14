import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/common.dart';
import '../account/public_profile_screen.dart';
import 'job_widgets.dart';
import 'jobs_screens.dart';

/// Companies I belong to, and creating one.
class MyCompaniesScreen extends StatefulWidget {
  const MyCompaniesScreen({super.key});

  @override
  State<MyCompaniesScreen> createState() => _MyCompaniesScreenState();
}

class _MyCompaniesScreenState extends State<MyCompaniesScreen> {
  int _v = 0;

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('شركاتي')),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.add_business_rounded),
        label: const Text('شركة جديدة'),
        onPressed: () async {
          final r = await Navigator.push(context, MaterialPageRoute(builder: (_) => const CompanyFormScreen()));
          if (r != null) setState(() => _v++);
        },
      ),
      body: Loader<List>(
        key: ValueKey(_v),
        load: () async => (await api.get('companies/mine')) as List,
        builder: (context, list, reload) => list.isEmpty
            ? ListView(children: const [
                SizedBox(height: 80),
                EmptyState(
                  icon: Icons.apartment_rounded,
                  title: 'عندك شركة وبدك توظّف؟',
                  body: 'اعمل صفحة لشركتك، انشر وظائف، واستقبل الطلبات وتابعها من هون.',
                ),
              ])
            : ListView.separated(
                padding: const EdgeInsets.all(16),
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (c, i) {
                  final co = list[i] as Map<String, dynamic>;
                  return Panel(
                    onTap: () async {
                      await Navigator.push(c, MaterialPageRoute(builder: (_) => CompanyManageScreen(company: co)));
                      reload();
                    },
                    child: Row(children: [
                      CompanyLogo(company: co),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text('${co['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                          Text(co['my_role'] == 'owner' ? 'مالك' : 'مسؤول توظيف', style: const TextStyle(color: BrandColors.textMuted)),
                        ]),
                      ),
                      if (co['is_verified'] == true) const Pill('موثّقة', icon: Icons.verified_rounded),
                    ]),
                  );
                },
              ),
      ),
    );
  }
}

class CompanyFormScreen extends StatefulWidget {
  const CompanyFormScreen({super.key, this.company});

  final Map<String, dynamic>? company;

  @override
  State<CompanyFormScreen> createState() => _CompanyFormScreenState();
}

class _CompanyFormScreenState extends State<CompanyFormScreen> {
  late final _name = TextEditingController(text: widget.company?['name'] ?? '');
  late final _about = TextEditingController(text: widget.company?['about'] ?? '');
  late final _address = TextEditingController(text: widget.company?['address'] ?? '');
  late final _phone = TextEditingController(text: widget.company?['phone'] ?? '');
  late final _website = TextEditingController(text: widget.company?['website'] ?? '');
  late Map<String, dynamic>? _city = widget.company?['city'];
  late Map<String, dynamic>? _category = widget.company?['category'];
  late String? _size = (widget.company?['size'] as String?)?.isEmpty == true ? null : widget.company?['size'];
  ApiError? _error;
  bool _busy = false;

  Future<void> _save() async {
    final api = SessionScope.read(context).api;
    setState(() { _busy = true; _error = null; });
    final body = {
      'name': _name.text.trim(), 'about': _about.text.trim(), 'address': _address.text.trim(),
      'phone': _phone.text.trim(), 'website': _website.text.trim(),
      'city_id': _city?['id'], 'category_id': _category?['id'], 'size': _size ?? '',
    };
    try {
      final r = widget.company == null ? await api.post('companies', body) : await api.patch('companies/${widget.company!['id']}', body);
      if (mounted) Navigator.pop(context, r);
    } on ApiError catch (e) {
      setState(() => _error = e);
      if (mounted && e.fields.isEmpty) toastError(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final catalog = SessionScope.of(context).catalog;
    return Scaffold(
      appBar: AppBar(title: Text(widget.company == null ? 'شركة جديدة' : 'تعديل الشركة')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(controller: _name, decoration: InputDecoration(labelText: 'اسم الشركة', errorText: _error?.field('name'))),
          const SizedBox(height: 12),
          PickerField(
            label: 'المجال',
            value: _category?['name'],
            icon: Icons.category_rounded,
            onTap: () async {
              final r = await pickFrom(context, 'مجال الشركة', catalog?.ofKind('job') ?? []);
              if (r != null) setState(() => _category = r);
            },
          ),
          const SizedBox(height: 12),
          PickerField(
            label: 'المدينة',
            value: _city?['name'],
            icon: Icons.place_rounded,
            onTap: () async {
              final r = await pickFrom(context, 'المدينة', catalog?.cities ?? [], sub: (m) => '${m['governorate']}');
              if (r != null) setState(() => _city = r);
            },
          ),
          const SizedBox(height: 12),
          TextField(controller: _address, decoration: const InputDecoration(labelText: 'العنوان (اختياري)')),
          const SizedBox(height: 12),
          DropdownButtonFormField<String>(
            initialValue: _size,
            decoration: const InputDecoration(labelText: 'عدد الموظفين'),
            items: const [
              DropdownMenuItem(value: '1-10', child: Text('1 – 10')),
              DropdownMenuItem(value: '11-50', child: Text('11 – 50')),
              DropdownMenuItem(value: '51-200', child: Text('51 – 200')),
              DropdownMenuItem(value: '201+', child: Text('أكتر من 200')),
            ],
            onChanged: (v) => setState(() => _size = v),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _phone,
            keyboardType: TextInputType.phone,
            textDirection: TextDirection.ltr,
            decoration: InputDecoration(labelText: 'هاتف الشركة (اختياري)', errorText: _error?.field('phone')),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _website,
            keyboardType: TextInputType.url,
            textDirection: TextDirection.ltr,
            decoration: InputDecoration(labelText: 'الموقع (اختياري)', hintText: 'https://', errorText: _error?.field('website')),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _about,
            maxLines: 5,
            decoration: const InputDecoration(labelText: 'عن الشركة', alignLabelWithHint: true),
          ),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _save, child: const Text('حفظ')),
        ],
      ),
    );
  }
}

class CompanyManageScreen extends StatefulWidget {
  const CompanyManageScreen({super.key, required this.company});

  final Map<String, dynamic> company;

  @override
  State<CompanyManageScreen> createState() => _CompanyManageScreenState();
}

class _CompanyManageScreenState extends State<CompanyManageScreen> {
  late Map<String, dynamic> co = widget.company;
  final _jobsKey = GlobalKey<PagedListState>();
  int _teamV = 0;

  bool get owner => co['my_role'] == 'owner';

  Future<void> _jobMenu(Map<String, dynamic> job) async {
    final api = SessionScope.read(context).api;
    final action = await showModalBottomSheet<String>(
      context: context,
      builder: (c) => SafeArea(
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          ListTile(leading: const Icon(Icons.groups_rounded), title: const Text('المتقدّمين'), onTap: () => Navigator.pop(c, 'apps')),
          ListTile(leading: const Icon(Icons.edit_rounded), title: const Text('تعديل'), onTap: () => Navigator.pop(c, 'edit')),
          if (job['status'] != 'open')
            ListTile(leading: const Icon(Icons.publish_rounded), title: const Text('نشر'), onTap: () => Navigator.pop(c, 'publish')),
          if (job['status'] == 'open')
            ListTile(leading: const Icon(Icons.lock_rounded), title: const Text('تسكير التقديم'), onTap: () => Navigator.pop(c, 'close')),
          if (job['status'] == 'draft')
            ListTile(
              leading: const Icon(Icons.delete_rounded, color: BrandColors.danger),
              title: const Text('حذف المسودة', style: TextStyle(color: BrandColors.danger)),
              onTap: () => Navigator.pop(c, 'delete'),
            ),
        ]),
      ),
    );
    if (action == null || !mounted) return;
    switch (action) {
      case 'apps':
        await Navigator.push(context, MaterialPageRoute(builder: (_) => ApplicantsScreen(job: job)));
      case 'edit':
        final full = await busy(context, () => api.get('jobs/${job['id']}'));
        if (full != null && mounted) {
          await Navigator.push(context, MaterialPageRoute(builder: (_) => JobFormScreen(company: co, job: full as Map<String, dynamic>)));
        }
      case 'publish':
        await busy(context, () => api.post('jobs/${job['id']}/publish'), done: 'انتشرت الوظيفة.');
      case 'close':
        await busy(context, () => api.post('jobs/${job['id']}/close'), done: 'تسكّر التقديم.');
      case 'delete':
        await busy(context, () => api.delete('jobs/${job['id']}'), done: 'انحذفت.');
    }
    _jobsKey.currentState?.reload();
  }

  Future<void> _addMember() async {
    final api = SessionScope.read(context).api;
    final phone = await askText(context, 'أضف مسؤول توظيف', hint: 'رقم موبايلو المسجّل بترياق جوب');
    if (phone == null || !mounted) return;
    await busy(context, () => api.post('companies/${co['id']}/members', {'phone': phone, 'role': 'recruiter'}), done: 'انضاف للفريق.');
    setState(() => _teamV++);
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return DefaultTabController(
      length: 2,
      child: Scaffold(
        appBar: AppBar(
          title: Text('${co['name']}'),
          actions: [
            if (owner)
              IconButton(
                tooltip: 'تعديل الشركة',
                icon: const Icon(Icons.edit_rounded),
                onPressed: () async {
                  final r = await Navigator.push(context, MaterialPageRoute(builder: (_) => CompanyFormScreen(company: co)));
                  if (r != null) setState(() => co = {...co, ...r as Map<String, dynamic>});
                },
              ),
          ],
          bottom: const TabBar(tabs: [Tab(text: 'الوظائف'), Tab(text: 'الفريق')]),
        ),
        floatingActionButton: Builder(
          builder: (c) => FloatingActionButton.extended(
            icon: const Icon(Icons.add_rounded),
            label: const Text('وظيفة جديدة'),
            onPressed: () async {
              await Navigator.push(c, MaterialPageRoute(builder: (_) => JobFormScreen(company: co)));
              _jobsKey.currentState?.reload();
            },
          ),
        ),
        body: TabBarView(children: [
          PagedList(
            key: _jobsKey,
            path: 'jobs/manage',
            query: {'company': co['id']},
            empty: const EmptyState(icon: Icons.post_add_rounded, title: 'ما نشرت وظائف لسا', body: 'اضغط "وظيفة جديدة" لتبلّش.'),
            itemBuilder: (c, j, reload) => JobCard(
              job: j,
              onChanged: reload,
              trailing: Column(children: [
                IconButton(icon: const Icon(Icons.more_vert_rounded), onPressed: () => _jobMenu(j)),
                if ((j['new_count'] ?? 0) > 0) Pill('${j['new_count']} جديد', color: BrandColors.jobs, background: BrandColors.jobsBg),
              ]),
            ),
          ),
          Loader<List>(
            key: ValueKey(_teamV),
            load: () async => (await api.get('companies/${co['id']}/members')) as List,
            builder: (context, members, reload) => ListView(
              padding: const EdgeInsets.all(16),
              children: [
                for (final m in members.cast<Map<String, dynamic>>())
                  Card(
                    child: ListTile(
                      leading: Avatar(name: '${m['name']}', size: 40),
                      title: Text('${m['name']}'),
                      subtitle: Text('${m['role_label']} · ${m['phone']}', textDirection: TextDirection.rtl),
                      trailing: owner && m['user_id'] != SessionScope.read(context).user?['id']
                          ? IconButton(
                              icon: const Icon(Icons.person_remove_rounded, color: BrandColors.danger),
                              onPressed: () async {
                                if (!await confirm(context, 'تشيل ${m['name']} من الفريق؟', ok: 'شيل', danger: true)) return;
                                if (!context.mounted) return;
                                await busy(context, () => api.delete('companies/${co['id']}/members/${m['id']}'));
                                reload();
                              },
                            )
                          : null,
                    ),
                  ),
                const SizedBox(height: 12),
                if (owner) OutlinedButton.icon(onPressed: _addMember, icon: const Icon(Icons.person_add_rounded), label: const Text('أضف مسؤول توظيف')),
              ],
            ),
          ),
        ]),
      ),
    );
  }
}

class JobFormScreen extends StatefulWidget {
  const JobFormScreen({super.key, required this.company, this.job});

  final Map<String, dynamic> company;
  final Map<String, dynamic>? job;

  @override
  State<JobFormScreen> createState() => _JobFormScreenState();
}

class _JobFormScreenState extends State<JobFormScreen> {
  late final j = widget.job ?? {};
  late final _title = TextEditingController(text: j['title'] ?? '');
  late final _desc = TextEditingController(text: j['description'] ?? '');
  late final _req = TextEditingController(text: j['requirements'] ?? '');
  late final _min = TextEditingController(text: j['salary_min']?.toString() ?? '');
  late final _max = TextEditingController(text: j['salary_max']?.toString() ?? '');
  late Map<String, dynamic>? _category = j['category'];
  late Map<String, dynamic>? _city = j['city'] ?? widget.company['city'];
  late String _type = j['employment_type'] ?? 'full_time';
  late String _workplace = j['workplace'] ?? 'onsite';
  late String _level = j['level'] ?? 'junior';
  late String _currency = j['currency'] ?? 'SYP';
  late List<String> _skills = ((j['skills'] as List?) ?? []).cast<String>();
  late DateTime? _deadline = j['deadline'] == null ? null : DateTime.tryParse(j['deadline']);
  ApiError? _error;
  bool _busy = false;

  Future<void> _save(bool publish) async {
    final api = SessionScope.read(context).api;
    setState(() { _busy = true; _error = null; });
    final body = {
      'company_id': widget.company['id'], 'title': _title.text.trim(), 'description': _desc.text.trim(),
      'requirements': _req.text.trim(), 'category_id': _category?['id'], 'city_id': _city?['id'],
      'employment_type': _type, 'workplace': _workplace, 'level': _level, 'currency': _currency,
      'salary_min': int.tryParse(_min.text.trim()), 'salary_max': int.tryParse(_max.text.trim()),
      'skills': _skills,
      'deadline': _deadline == null ? null : '${_deadline!.year}-${_deadline!.month.toString().padLeft(2, '0')}-${_deadline!.day.toString().padLeft(2, '0')}',
    };
    try {
      if (widget.job == null) {
        await api.post('jobs', {...body, 'publish': publish});
      } else {
        await api.patch('jobs/${widget.job!['id']}', body);
        if (publish && widget.job!['status'] != 'open') await api.post('jobs/${widget.job!['id']}/publish');
      }
      if (mounted) {
        toast(context, publish ? 'انتشرت الوظيفة.' : 'انحفظت.');
        Navigator.pop(context, true);
      }
    } on ApiError catch (e) {
      setState(() => _error = e);
      if (mounted) toastError(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  Widget _segment(String label, String value, Map<String, String> options, ValueChanged<String> onChanged) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
      const SizedBox(height: 6),
      Wrap(spacing: 6, runSpacing: 6, children: [
        for (final e in options.entries) ChoiceChip(label: Text(e.value), selected: value == e.key, onSelected: (_) => onChanged(e.key)),
      ]),
      const SizedBox(height: 12),
    ],
  );

  @override
  Widget build(BuildContext context) {
    final catalog = SessionScope.of(context).catalog;
    return Scaffold(
      appBar: AppBar(title: Text(widget.job == null ? 'وظيفة جديدة' : 'تعديل الوظيفة')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(controller: _title, decoration: InputDecoration(labelText: 'المسمى الوظيفي', errorText: _error?.field('title'))),
          const SizedBox(height: 12),
          PickerField(
            label: 'المجال',
            value: _category?['name'],
            error: _error?.field('category_id'),
            onTap: () async {
              final r = await pickFrom(context, 'المجال', catalog?.ofKind('job') ?? []);
              if (r != null) setState(() => _category = r);
            },
          ),
          const SizedBox(height: 12),
          PickerField(
            label: 'المدينة',
            value: _city?['name'],
            onTap: () async {
              final r = await pickFrom(context, 'المدينة', catalog?.cities ?? [], sub: (m) => '${m['governorate']}');
              if (r != null) setState(() => _city = r);
            },
          ),
          const SizedBox(height: 16),
          _segment('نوع الدوام', _type, {'full_time': 'كامل', 'part_time': 'جزئي', 'contract': 'عقد', 'internship': 'تدريب'},
              (v) => setState(() => _type = v)),
          _segment('مكان العمل', _workplace, {'onsite': 'بالمكتب', 'remote': 'عن بعد', 'hybrid': 'مختلط'}, (v) => setState(() => _workplace = v)),
          _segment('الخبرة', _level, {'none': 'بلا خبرة', 'junior': 'مبتدئ', 'mid': 'متوسط', 'senior': 'خبير'}, (v) => setState(() => _level = v)),
          Row(children: [
            Expanded(child: TextField(controller: _min, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'الراتب من'))),
            const SizedBox(width: 8),
            Expanded(
              child: TextField(controller: _max, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'لـ', errorText: _error?.field('salary_max'))),
            ),
            const SizedBox(width: 8),
            DropdownButton<String>(
              value: _currency,
              items: const [DropdownMenuItem(value: 'SYP', child: Text('ل.س')), DropdownMenuItem(value: 'USD', child: Text('\$'))],
              onChanged: (v) => setState(() => _currency = v!),
            ),
          ]),
          const Padding(
            padding: EdgeInsets.only(top: 4, bottom: 12),
            child: Text('اتركو فاضي إذا الراتب حسب المقابلة.', style: TextStyle(color: BrandColors.textMuted, fontSize: 12)),
          ),
          TextField(
            controller: _desc,
            maxLines: 6,
            decoration: InputDecoration(labelText: 'وصف الوظيفة', alignLabelWithHint: true, errorText: _error?.field('description')),
          ),
          const SizedBox(height: 12),
          TextField(controller: _req, maxLines: 4, decoration: const InputDecoration(labelText: 'المتطلبات', alignLabelWithHint: true)),
          const SizedBox(height: 12),
          TagsField(tags: _skills, onChanged: (t) => setState(() => _skills = t)),
          const SizedBox(height: 12),
          PickerField(
            label: 'آخر موعد للتقديم (اختياري)',
            value: _deadline == null ? null : dateOnly(_deadline!.toIso8601String()),
            icon: Icons.event_rounded,
            error: _error?.field('deadline'),
            onTap: () async {
              final d = await showDatePicker(
                context: context,
                firstDate: DateTime.now(),
                lastDate: DateTime.now().add(const Duration(days: 180)),
                initialDate: _deadline ?? DateTime.now().add(const Duration(days: 30)),
              );
              setState(() => _deadline = d);
            },
          ),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : () => _save(true), child: const Text('نشر')),
          const SizedBox(height: 10),
          if (widget.job == null || widget.job!['status'] == 'draft')
            OutlinedButton(onPressed: _busy ? null : () => _save(false), child: const Text('حفظ كمسودة')),
        ],
      ),
    );
  }
}

/// Applicants of one job, with the status pipeline.
class ApplicantsScreen extends StatefulWidget {
  const ApplicantsScreen({super.key, required this.job});

  final Map<String, dynamic> job;

  @override
  State<ApplicantsScreen> createState() => _ApplicantsScreenState();
}

class _ApplicantsScreenState extends State<ApplicantsScreen> {
  String? _status;
  final _list = GlobalKey<PagedListState>();

  static const statuses = {
    'new': 'جديد', 'reviewing': 'مراجعة', 'interview': 'مقابلة', 'offered': 'عرض عمل', 'hired': 'تم التوظيف', 'rejected': 'مرفوض',
  };

  Future<void> _open(Map<String, dynamic> a) async {
    final api = SessionScope.read(context).api;
    final applicant = a['applicant'] as Map<String, dynamic>;
    await showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      builder: (c) => SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.fromLTRB(20, 0, 20, 20),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [
              Avatar(url: applicant['photo'], name: '${applicant['name']}', size: 56),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${applicant['name']}', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                  Text('${applicant['headline']}', style: const TextStyle(color: BrandColors.textMuted)),
                ]),
              ),
              statusPill('${a['status']}', '${a['status_label']}'),
            ]),
            const SizedBox(height: 12),
            if ('${a['cover_letter']}'.isNotEmpty) Panel(child: Text('${a['cover_letter']}', style: const TextStyle(height: 1.6))),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(
                child: OutlinedButton.icon(
                  icon: const Icon(Icons.description_rounded),
                  label: const Text('السيرة'),
                  onPressed: () => Navigator.push(c, MaterialPageRoute(builder: (_) => PublicProfileScreen(userId: applicant['id'] as int))),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton.icon(
                  icon: const Icon(Icons.call_rounded),
                  label: const Text('اتصال'),
                  onPressed: () => call(c, '${applicant['phone']}'),
                ),
              ),
            ]),
            const SizedBox(height: 14),
            const Text('غيّر الحالة', style: TextStyle(fontWeight: FontWeight.w800)),
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final s in ['reviewing', 'interview', 'offered', 'hired', 'rejected'])
                ActionChip(
                  label: Text(statuses[s]!),
                  onPressed: a['status'] == s || a['status'] == 'withdrawn'
                      ? null
                      : () async {
                          final body = <String, dynamic>{'status': s};
                          if (s == 'interview') {
                            final d = await showDatePicker(
                              context: c,
                              firstDate: DateTime.now(),
                              lastDate: DateTime.now().add(const Duration(days: 60)),
                            );
                            if (d == null || !c.mounted) return;
                            final t = await showTimePicker(context: c, initialTime: const TimeOfDay(hour: 10, minute: 0));
                            if (t == null) return;
                            body['interview_at'] = DateTime(d.year, d.month, d.day, t.hour, t.minute).toUtc().toIso8601String();
                          }
                          if (!c.mounted) return;
                          final msg = await askText(c, 'رسالة للمتقدّم (اختياري)', required: false);
                          if (msg != null && msg.isNotEmpty) body['message'] = msg;
                          if (!c.mounted) return;
                          final r = await busy(c, () => api.patch('applications/${a['id']}', body), done: 'انبعتت الحالة للمتقدّم.');
                          if (r != null && c.mounted) Navigator.pop(c);
                        },
                ),
            ]),
          ]),
        ),
      ),
    );
    _list.currentState?.reload();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text('المتقدّمين · ${widget.job['title']}')),
    body: Column(children: [
      SizedBox(
        height: 46,
        child: ListView(
          scrollDirection: Axis.horizontal,
          padding: const EdgeInsets.symmetric(horizontal: 16),
          children: [
            ChoiceChip(label: const Text('الكل'), selected: _status == null, onSelected: (_) => setState(() => _status = null)),
            for (final e in statuses.entries) ...[
              const SizedBox(width: 6),
              ChoiceChip(label: Text(e.value), selected: _status == e.key, onSelected: (_) => setState(() => _status = e.key)),
            ],
          ],
        ),
      ),
      Expanded(
        child: PagedList(
          key: _list,
          path: 'jobs/${widget.job['id']}/applications',
          query: {'status': _status},
          empty: const EmptyState(icon: Icons.inbox_rounded, title: 'ما في طلبات هون'),
          itemBuilder: (c, a, reload) {
            final ap = a['applicant'] as Map<String, dynamic>;
            return Panel(
              onTap: () => _open(a),
              child: Row(children: [
                Avatar(url: ap['photo'], name: '${ap['name']}'),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${ap['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                    Text('${ap['headline']}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: BrandColors.textMuted)),
                    Text('${ap['city']?['name'] ?? ''} · ${ago(a['created_at'])}', style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                  ]),
                ),
                statusPill('${a['status']}', '${a['status_label']}'),
              ]),
            );
          },
        ),
      ),
    ]),
  );
}

/// Keeps the jobs import used for navigation from this file.
Route<void> jobRoute(int id) => MaterialPageRoute(builder: (_) => JobDetailScreen(id: id));
