import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';
import '../account/public_profile_screen.dart';
import '../trades/trades_screens.dart' show materialIcon;

class FreelanceScreen extends StatefulWidget {
  const FreelanceScreen({super.key});

  @override
  State<FreelanceScreen> createState() => _FreelanceScreenState();
}

class _FreelanceScreenState extends State<FreelanceScreen> {
  final _q = TextEditingController();
  int? _category;
  final _mine = GlobalKey<PagedListState>();

  @override
  Widget build(BuildContext context) {
    final cats = SessionScope.of(context).catalog?.ofKind('freelance') ?? [];
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('الفريلانس'),
          bottom: const TabBar(tabs: [Tab(text: 'مشاريع'), Tab(text: 'مشاريعي'), Tab(text: 'شغلي')]),
        ),
        floatingActionButton: FloatingActionButton.extended(
          icon: const Icon(Icons.add_rounded),
          label: const Text('انشر مشروع'),
          onPressed: () async {
            await Navigator.push(context, MaterialPageRoute(builder: (_) => const ProjectFormScreen()));
            _mine.currentState?.reload();
          },
        ),
        body: TabBarView(children: [
          Column(children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
              child: TextField(
                controller: _q,
                onSubmitted: (_) => setState(() {}),
                decoration: const InputDecoration(hintText: 'ابحث بالمشاريع…', prefixIcon: Icon(Icons.search_rounded)),
              ),
            ),
            SizedBox(
              height: 46,
              child: ListView(
                scrollDirection: Axis.horizontal,
                padding: const EdgeInsets.symmetric(horizontal: 16),
                children: [
                  ChoiceChip(label: const Text('الكل'), selected: _category == null, onSelected: (_) => setState(() => _category = null)),
                  for (final c in cats) ...[
                    const SizedBox(width: 6),
                    ChoiceChip(label: Text('${c['name']}'), selected: _category == c['id'], onSelected: (_) => setState(() => _category = c['id'] as int)),
                  ],
                ],
              ),
            ),
            Expanded(
              child: PagedList(
                path: 'projects',
                query: {'q': _q.text.trim(), 'category': _category},
                empty: const EmptyState(icon: Icons.laptop_mac_rounded, title: 'ما في مشاريع مفتوحة بهالبحث'),
                itemBuilder: (c, p, reload) => ProjectCard(p: p, onChanged: reload),
              ),
            ),
          ]),
          PagedList(
            key: _mine,
            path: 'projects/mine',
            empty: const EmptyState(icon: Icons.post_add_rounded, title: 'عندك شغل بدك حدا يعملو؟', body: 'انشر مشروع واستقبل عروض من مستقلين سوريين، والدفع مضمون عن طريق ترياق بنك.'),
            itemBuilder: (c, p, reload) => ProjectCard(p: p, onChanged: reload),
          ),
          PagedList(
            path: 'projects/working',
            empty: const EmptyState(icon: Icons.work_history_rounded, title: 'لسا ما انقبل ولا عرض إلك', body: 'فعّل "مستقل" بملفك وقدّم عروض عالمشاريع.'),
            itemBuilder: (c, p, reload) => ProjectCard(p: p, onChanged: reload),
          ),
        ]),
      ),
    );
  }
}

class ProjectCard extends StatelessWidget {
  const ProjectCard({super.key, required this.p, this.onChanged});

  final Map<String, dynamic> p;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) => Panel(
    onTap: () async {
      await Navigator.push(context, MaterialPageRoute(builder: (_) => ProjectDetailScreen(id: p['id'] as int)));
      onChanged?.call();
    },
    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        IconTile(materialIcon(p['category']['icon']), size: 42, color: BrandColors.freelance, background: BrandColors.freelanceBg),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${p['title']}', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
            Text('${p['category']['name']} · ${p['client']['name']}', style: const TextStyle(color: BrandColors.textMuted, fontSize: 13)),
          ]),
        ),
      ]),
      const SizedBox(height: 8),
      Text('${p['description']}', maxLines: 2, overflow: TextOverflow.ellipsis, style: const TextStyle(color: BrandColors.textMuted)),
      const SizedBox(height: 8),
      Wrap(spacing: 6, runSpacing: 6, children: [
        Pill('${money(p['budget_min'] as num)} – ${money(p['budget_max'] as num)}', color: BrandColors.freelance, background: BrandColors.freelanceBg),
        Pill('${p['duration_days']} يوم', icon: Icons.timer_rounded),
        if (p['status'] == 'open') Pill('${p['proposals_count']} عرض') else statusPill('${p['status']}', '${p['status_label']}'),
      ]),
    ]),
  );
}

class ProjectFormScreen extends StatefulWidget {
  const ProjectFormScreen({super.key});

  @override
  State<ProjectFormScreen> createState() => _ProjectFormScreenState();
}

class _ProjectFormScreenState extends State<ProjectFormScreen> {
  final _title = TextEditingController(), _desc = TextEditingController(), _min = TextEditingController(), _max = TextEditingController(), _days = TextEditingController(text: '7');
  Map<String, dynamic>? _category;
  List<String> _skills = [];
  ApiError? _error;
  bool _busy = false;

  Future<void> _save() async {
    final api = SessionScope.read(context).api;
    setState(() { _busy = true; _error = null; });
    try {
      await api.post('projects', {
        'title': _title.text.trim(), 'description': _desc.text.trim(), 'category_id': _category?['id'], 'skills': _skills,
        'budget_min': int.tryParse(_min.text.trim()), 'budget_max': int.tryParse(_max.text.trim()), 'duration_days': int.tryParse(_days.text.trim()),
      });
      if (mounted) {
        toast(context, 'انتشر مشروعك. رح توصلك العروض.');
        Navigator.pop(context, true);
      }
    } on ApiError catch (e) {
      setState(() => _error = e);
      if (mounted) toastError(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final cats = SessionScope.of(context).catalog?.ofKind('freelance') ?? [];
    return Scaffold(
      appBar: AppBar(title: const Text('مشروع جديد')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        TextField(controller: _title, decoration: InputDecoration(labelText: 'عنوان المشروع', errorText: _error?.field('title'))),
        const SizedBox(height: 12),
        PickerField(
          label: 'المجال',
          value: _category?['name'],
          error: _error?.field('category_id'),
          onTap: () async {
            final r = await pickFrom(context, 'المجال', cats);
            if (r != null) setState(() => _category = r);
          },
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _desc,
          maxLines: 6,
          decoration: InputDecoration(labelText: 'شو بدك بالتفصيل', alignLabelWithHint: true, errorText: _error?.field('description')),
        ),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: TextField(controller: _min, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'الميزانية من (ل.س)', errorText: _error?.field('budget_min')))),
          const SizedBox(width: 8),
          Expanded(child: TextField(controller: _max, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'لـ (ل.س)', errorText: _error?.field('budget_max')))),
        ]),
        const SizedBox(height: 12),
        TextField(controller: _days, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'المدة المتوقعة (أيام)', errorText: _error?.field('duration_days'))),
        const SizedBox(height: 12),
        TagsField(tags: _skills, onChanged: (t) => setState(() => _skills = t), label: 'المهارات المطلوبة', max: 15),
        const SizedBox(height: 16),
        Container(
          padding: const EdgeInsets.all(12),
          decoration: BoxDecoration(color: BrandColors.freelanceBg, borderRadius: BorderRadius.circular(12)),
          child: const Text(
            'كيف بيمشي الدفع؟ بتختار مستقل، بتحجز مبلغ كل مرحلة من محفظتك بترياق بنك، والمبلغ بيضل محجوز لحتى توافق عالتسليم.',
            style: TextStyle(color: BrandColors.freelance, height: 1.6),
          ),
        ),
        const SizedBox(height: 20),
        FilledButton(onPressed: _busy ? null : _save, child: const Text('نشر المشروع')),
      ]),
    );
  }
}

class ProjectDetailScreen extends StatefulWidget {
  const ProjectDetailScreen({super.key, required this.id});

  final int id;

  @override
  State<ProjectDetailScreen> createState() => _ProjectDetailScreenState();
}

class _ProjectDetailScreenState extends State<ProjectDetailScreen> {
  int _v = 0;

  void _reload() => setState(() => _v++);

  Future<void> _post(String path, [Map<String, dynamic>? body, String? done]) async {
    final r = await busy(context, () => SessionScope.read(context).api.post(path, body), done: done);
    if (r != null) _reload();
  }

  Future<void> _propose(Map<String, dynamic>? mine) async {
    final amount = TextEditingController(text: mine?['amount']?.toString() ?? '');
    final days = TextEditingController(text: mine?['days']?.toString() ?? '');
    final cover = TextEditingController(text: mine?['cover_letter'] ?? '');
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('عرضك', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          const SizedBox(height: 12),
          Row(children: [
            Expanded(child: TextField(controller: amount, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ (ل.س)'))),
            const SizedBox(width: 8),
            Expanded(child: TextField(controller: days, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'خلال كم يوم'))),
          ]),
          const SizedBox(height: 10),
          TextField(controller: cover, maxLines: 5, decoration: const InputDecoration(labelText: 'ليش إنت المناسب؟', alignLabelWithHint: true)),
          const SizedBox(height: 14),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('ابعت العرض')),
        ]),
      ),
    );
    if (ok != true || !mounted) return;
    try {
      await SessionScope.read(context).api.post('projects/${widget.id}/propose', {
        'amount': int.tryParse(amount.text.trim()) ?? 0, 'days': int.tryParse(days.text.trim()) ?? 0, 'cover_letter': cover.text.trim(),
      });
      if (mounted) toast(context, 'انبعت عرضك.');
      _reload();
    } on ApiError catch (e) {
      if (mounted) toastError(context, e);
    }
  }

  Future<void> _addMilestone() async {
    final title = TextEditingController(), amount = TextEditingController();
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('مرحلة جديدة', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          const SizedBox(height: 12),
          TextField(controller: title, decoration: const InputDecoration(labelText: 'شو بتتضمن')),
          const SizedBox(height: 10),
          TextField(controller: amount, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ (ل.س)')),
          const SizedBox(height: 14),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('إضافة')),
        ]),
      ),
    );
    if (ok == true) await _post('projects/${widget.id}/milestones', {'title': title.text.trim(), 'amount': int.tryParse(amount.text.trim()) ?? 0});
  }

  Future<void> _fund(Map<String, dynamic> m) async {
    final api = SessionScope.read(context).api;
    final r = await busy(context, () => api.post('milestones/${m['id']}/fund'));
    if (r == null || !mounted) return;
    if (r['status'] == 'funded') {
      toast(context, 'انحجز المبلغ.');
    } else if ('${r['pay_link']}'.isNotEmpty) {
      await openLink(context, '${r['pay_link']}');
      if (mounted) toast(context, 'ادفع بتطبيق ترياق بنك، وبعدين اضغط "تحقق من الدفع".');
    }
    _reload();
  }

  Widget _milestone(Map<String, dynamic> m, bool client, bool freelancer) {
    final s = '${m['status']}';
    String mid(String action) => 'milestones/${m['id']}/$action';
    final actions = <Widget>[
      if (client && s == 'pending') FilledButton(onPressed: () => _fund(m), child: const Text('احجز المبلغ بترياق بنك')),
      if (client && s == 'awaiting_payment') ...[
        FilledButton(onPressed: () => openLink(context, '${m['pay_link']}'), child: const Text('افتح الدفع بترياق بنك')),
        OutlinedButton(onPressed: () => _post(mid('refresh'), null), child: const Text('تحقق من الدفع')),
      ],
      if (client && (s == 'pending' || s == 'awaiting_payment'))
        TextButton(onPressed: () => _post(mid('cancel'), null, 'انلغت المرحلة.'), child: const Text('إلغاء المرحلة')),
      if (client && s == 'funded')
        TextButton(
          onPressed: () async {
            final why = await askText(context, 'ليش بدك ترجّع المبلغ؟', required: false);
            if (why != null) await _post(mid('refund'), {'reason': why}, 'رجع المبلغ لمحفظتك.');
          },
          child: const Text('رجّع المبلغ (قبل التسليم)'),
        ),
      if (client && s == 'submitted') ...[
        FilledButton(
          onPressed: () async {
            if (await confirm(context, 'توافق عالتسليم؟', body: 'المبلغ (${money(m['amount'] as num)}) رح يتحوّل للمستقل وما بيرجع.', ok: 'موافق')) {
              await _post(mid('approve'), null, 'تمت الموافقة.');
            }
          },
          child: const Text('موافق، حوّل المبلغ'),
        ),
        OutlinedButton(
          onPressed: () async {
            final n = await askText(context, 'شو بدك يتعدّل؟');
            if (n != null) await _post(mid('revise'), {'note': n}, 'انبعت طلب التعديل.');
          },
          child: const Text('اطلب تعديل'),
        ),
      ],
      if (freelancer && s == 'funded')
        FilledButton(
          onPressed: () async {
            final note = TextEditingController(), link = TextEditingController();
            final ok = await showModalBottomSheet<bool>(
              context: context,
              isScrollControlled: true,
              builder: (c) => Padding(
                padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
                child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  const Text('سلّم الشغل', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                  const SizedBox(height: 12),
                  TextField(controller: note, maxLines: 3, decoration: const InputDecoration(labelText: 'شو سلّمت')),
                  const SizedBox(height: 10),
                  TextField(controller: link, textDirection: TextDirection.ltr, decoration: const InputDecoration(labelText: 'رابط الملفات (اختياري)', hintText: 'https://')),
                  const SizedBox(height: 14),
                  FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('تسليم')),
                ]),
              ),
            );
            if (ok == true) await _post(mid('submit'), {'note': note.text.trim(), 'link': link.text.trim()}, 'انبعت التسليم.');
          },
          child: const Text('سلّم الشغل'),
        ),
      if ((client || freelancer) && s == 'submitted')
        TextButton(
          style: TextButton.styleFrom(foregroundColor: BrandColors.danger),
          onPressed: () async {
            final why = await askText(context, 'شو المشكلة؟', hint: 'فريق ترياق رح يراجع ويقرر');
            if (why != null) await _post(mid('dispute'), {'reason': why}, 'انبعت للإدارة.');
          },
          child: const Text('في خلاف'),
        ),
    ];
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Panel(
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Row(children: [
            Expanded(child: Text('${m['title']}', style: const TextStyle(fontWeight: FontWeight.w800))),
            Text(money(m['amount'] as num), style: const TextStyle(fontWeight: FontWeight.w800, color: BrandColors.forest)),
          ]),
          const SizedBox(height: 6),
          Row(children: [
            statusPill(s, '${m['status_label']}'),
            if (m['due_date'] != null) ...[const SizedBox(width: 6), Pill('التسليم ${dateOnly(m['due_date'])}', icon: Icons.event_rounded)],
          ]),
          if ('${m['revision_note']}'.isNotEmpty) InfoRow(Icons.edit_note_rounded, 'طلب تعديل: ${m['revision_note']}'),
          if ('${m['delivery_note']}'.isNotEmpty && s != 'funded') InfoRow(Icons.inventory_2_rounded, '${m['delivery_note']}'),
          if ('${m['delivery_link']}'.isNotEmpty)
            TextButton.icon(icon: const Icon(Icons.link_rounded), label: const Text('افتح التسليم'), onPressed: () => openLink(context, '${m['delivery_link']}')),
          if ('${m['dispute_reason']}'.isNotEmpty) InfoRow(Icons.gavel_rounded, 'الخلاف: ${m['dispute_reason']}'),
          if (actions.isNotEmpty) ...[const SizedBox(height: 8), for (final a in actions) Padding(padding: const EdgeInsets.only(top: 6), child: a)],
        ]),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    final me = SessionScope.of(context).user?['id'];
    return Scaffold(
      appBar: AppBar(title: const Text('المشروع')),
      body: Loader<Map<String, dynamic>>(
        key: ValueKey(_v),
        load: () async {
          final p = (await api.get('projects/${widget.id}')) as Map<String, dynamic>;
          if (p['is_mine'] == true && p['status'] == 'open') p['proposals'] = await api.get('projects/${widget.id}/proposals');
          return p;
        },
        builder: (context, p, reload) {
          final client = p['is_mine'] == true;
          final freelancer = p['freelancer'] != null && p['freelancer']['id'] == me;
          final status = '${p['status']}';
          final myProposal = p['my_proposal'] as Map<String, dynamic>?;
          final milestones = ((p['milestones'] as List?) ?? []).cast<Map<String, dynamic>>();
          final totals = p['totals'] as Map<String, dynamic>?;
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 40),
            children: [
              Panel(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text('${p['title']}', style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800))),
                    statusPill(status, '${p['status_label']}'),
                  ]),
                  const SizedBox(height: 4),
                  Text('${p['category']['name']} · نشرو ${p['client']['name']} ${ago(p['created_at'])}', style: const TextStyle(color: BrandColors.textMuted)),
                  const Divider(height: 22),
                  Text('${p['description']}', style: const TextStyle(height: 1.7)),
                  const SizedBox(height: 10),
                  InfoRow(Icons.payments_rounded, 'الميزانية: ${money(p['budget_min'] as num)} – ${money(p['budget_max'] as num)}'),
                  InfoRow(Icons.timer_rounded, 'المدة: ${p['duration_days']} يوم'),
                  if ((p['skills'] as List).isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Wrap(spacing: 6, runSpacing: 6, children: [for (final s in p['skills'] as List) Chip(label: Text('$s'))]),
                  ],
                ]),
              ),
              if (p['freelancer'] != null) ...[
                const SectionHeader('المستقل'),
                Panel(
                  onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PublicProfileScreen(userId: p['freelancer']['id'] as int))),
                  child: Row(children: [
                    Avatar(url: p['freelancer']['photo'], name: '${p['freelancer']['name']}'),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('${p['freelancer']['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                        Text('${stars(p['freelancer']['rating'] as num?)} · ${p['freelancer']['completed']} مشروع', style: const TextStyle(color: BrandColors.textMuted)),
                      ]),
                    ),
                    if (p['contact_phone'] != null) IconButton.filledTonal(icon: const Icon(Icons.call_rounded), onPressed: () => call(context, '${p['contact_phone']}')),
                  ]),
                ),
              ],
              if (freelancer && p['contact_phone'] != null) ...[
                const SizedBox(height: 8),
                OutlinedButton.icon(icon: const Icon(Icons.call_rounded), label: const Text('اتصل بصاحب المشروع'), onPressed: () => call(context, '${p['contact_phone']}')),
              ],
              if (totals != null && milestones.isNotEmpty) ...[
                const SizedBox(height: 12),
                Row(children: [
                  for (final (label, key, color) in [('محجوز', 'escrow', BrandColors.warning), ('مدفوع', 'released', BrandColors.incoming), ('راجع', 'refunded', BrandColors.textMuted)])
                    Expanded(
                      child: Panel(
                        padding: const EdgeInsets.all(10),
                        child: Column(children: [
                          Text(label, style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                          Text(money(totals[key] as num), style: TextStyle(fontWeight: FontWeight.w800, color: color, fontSize: 13)),
                        ]),
                      ),
                    ),
                ].expand((w) => [w, const SizedBox(width: 6)]).toList()..removeLast()),
              ],
              if (milestones.isNotEmpty) ...[
                SectionHeader('المراحل', action: client && status == 'in_progress' ? 'إضافة مرحلة' : null, onAction: _addMilestone),
                for (final m in milestones) _milestone(m, client, freelancer),
              ],
              if (client && status == 'open') ...[
                SectionHeader('العروض (${(p['proposals'] as List).length})'),
                if ((p['proposals'] as List).isEmpty)
                  const Panel(child: Text('لسا ما وصلت عروض.', style: TextStyle(color: BrandColors.textMuted))),
                for (final pr in (p['proposals'] as List).cast<Map<String, dynamic>>())
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Panel(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                        Row(children: [
                          Avatar(url: pr['freelancer']['photo'], name: '${pr['freelancer']['name']}', size: 42),
                          const SizedBox(width: 10),
                          Expanded(
                            child: InkWell(
                              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PublicProfileScreen(userId: pr['freelancer']['id'] as int))),
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text('${pr['freelancer']['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                                Text('${stars(pr['freelancer']['rating'] as num?)} · ${pr['freelancer']['completed']} مشروع',
                                    style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                              ]),
                            ),
                          ),
                          Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                            Text(money(pr['amount'] as num), style: const TextStyle(fontWeight: FontWeight.w800, color: BrandColors.forest)),
                            Text('${pr['days']} يوم', style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                          ]),
                        ]),
                        const SizedBox(height: 8),
                        Text('${pr['cover_letter']}', style: const TextStyle(height: 1.6)),
                        const SizedBox(height: 8),
                        FilledButton(
                          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(44)),
                          onPressed: () async {
                            if (await confirm(context, 'توظّف ${pr['freelancer']['name']}؟', body: 'باقي العروض رح تنرفض. بعدها بتحجز المبلغ بترياق بنك.', ok: 'توظيف')) {
                              await _post('projects/${widget.id}/hire', {'proposal_id': pr['id']}, 'تم! احجز مبلغ المرحلة الأولى ليبلّش.');
                            }
                          },
                          child: const Text('وظّف'),
                        ),
                      ]),
                    ),
                  ),
              ],
              if (!client && status == 'open') ...[
                const SizedBox(height: 16),
                if (myProposal != null && myProposal['status'] == 'pending')
                  Panel(
                    child: Row(children: [
                      Expanded(child: Text('عرضك: ${money(myProposal['amount'] as num)} · ${myProposal['days']} يوم', style: const TextStyle(fontWeight: FontWeight.w800))),
                      TextButton(onPressed: () => _propose(myProposal), child: const Text('عدّل')),
                      TextButton(onPressed: () => _post('projects/${widget.id}/withdraw-proposal', null, 'انسحب عرضك.'), child: const Text('اسحب')),
                    ]),
                  )
                else
                  FilledButton.icon(icon: const Icon(Icons.send_rounded), label: const Text('قدّم عرض'), onPressed: () => _propose(null)),
              ],
              if (client && status == 'in_progress') ...[
                const SizedBox(height: 12),
                OutlinedButton(onPressed: () => _post('projects/${widget.id}/complete', null, 'خلص المشروع!'), child: const Text('خلص المشروع')),
              ],
              if (client && status == 'completed' && p['review'] == null) ...[
                const SizedBox(height: 12),
                FilledButton.icon(
                  icon: const Icon(Icons.star_rounded),
                  label: const Text('قيّم المستقل'),
                  onPressed: () async {
                    final r = await askRating(context, 'كيف كان شغل المستقل؟');
                    if (r != null) await _post('projects/${widget.id}/review', {'rating': r.$1, 'comment': r.$2}, 'شكراً!');
                  },
                ),
              ],
              if (client && (status == 'open' || status == 'in_progress')) ...[
                const SizedBox(height: 8),
                TextButton(
                  style: TextButton.styleFrom(foregroundColor: BrandColors.danger),
                  onPressed: () async {
                    if (await confirm(context, 'تلغي المشروع؟', ok: 'إلغاء', danger: true)) await _post('projects/${widget.id}/cancel', null, 'انلغى.');
                  },
                  child: const Text('إلغاء المشروع'),
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}

class PayoutsScreen extends StatelessWidget {
  const PayoutsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('مستحقاتي')),
      body: Loader<Map<String, dynamic>>(
        load: () async => (await api.get('payouts/mine')) as Map<String, dynamic>,
        builder: (context, d, reload) {
          final items = (d['items'] as List).cast<Map<String, dynamic>>();
          return ListView(padding: const EdgeInsets.all(16), children: [
            BrandHero(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('مستحق إلك', style: TextStyle(color: Colors.white.withValues(alpha: .85))),
                Text(money(d['owed'] as num), style: const TextStyle(color: Colors.white, fontSize: 26, fontWeight: FontWeight.w800)),
                const SizedBox(height: 6),
                Text('بيوصل على محفظتك بترياق بنك خلال يومين شغل.', style: TextStyle(color: Colors.white.withValues(alpha: .85), fontSize: 12.5)),
              ]),
            ),
            const SizedBox(height: 12),
            if (items.isEmpty) const EmptyState(icon: Icons.account_balance_wallet_rounded, title: 'ما في مستحقات لسا'),
            for (final p in items)
              Card(
                child: ListTile(
                  title: Text('${p['project']} · ${p['milestone']}'),
                  subtitle: Text('${money(p['gross'] as num)} − عمولة ${money(p['fee'] as num)}${p['reference'] != '' ? '\nمرجع: ${p['reference']}' : ''}'),
                  trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                    Text(money(p['net'] as num), style: const TextStyle(fontWeight: FontWeight.w800)),
                    statusPill('${p['status']}', '${p['status_label']}'),
                  ]),
                ),
              ),
          ]);
        },
      ),
    );
  }
}
