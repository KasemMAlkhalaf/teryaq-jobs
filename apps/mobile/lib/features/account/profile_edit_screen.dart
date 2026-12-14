import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:latlong2/latlong.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';
import '../../widgets/map_pick.dart';

/// Edit my profile: CV, the three switches, photo, experience and education.
class ProfileEditScreen extends StatefulWidget {
  const ProfileEditScreen({super.key});

  @override
  State<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends State<ProfileEditScreen> {
  Map<String, dynamic>? p;
  Object? _loadError;
  final _headline = TextEditingController(), _bio = TextEditingController(), _rate = TextEditingController();
  Map<String, dynamic>? _city;
  Set<int> _cats = {};
  List<String> _skills = [];
  bool _openToWork = false, _trades = false, _freelance = false, _showPhone = false, _busy = false;
  double? _lat, _lng;
  double _radius = 10;
  String _rateCurrency = 'USD';
  ApiError? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final s = SessionScope.read(context);
    try {
      await s.loadCatalog();
      final data = (await s.api.get('profile')) as Map<String, dynamic>;
      _fill(data);
    } catch (e) {
      setState(() => _loadError = e);
    }
  }

  void _fill(Map<String, dynamic> d) {
    setState(() {
      p = d;
      _headline.text = d['headline'] ?? '';
      _bio.text = d['bio'] ?? '';
      _rate.text = d['hourly_rate']?.toString() ?? '';
      _city = d['city'];
      _cats = {for (final c in d['categories'] as List) c['id'] as int};
      _skills = (d['skills'] as List).cast<String>();
      _openToWork = d['open_to_work'] == true;
      _trades = d['is_tradesperson'] == true;
      _freelance = d['is_freelancer'] == true;
      _showPhone = d['show_phone'] == true;
      _lat = (d['lat'] as num?)?.toDouble();
      _lng = (d['lng'] as num?)?.toDouble();
      _radius = ((d['service_radius_km'] as num?) ?? 10).toDouble();
      _rateCurrency = d['rate_currency'] ?? 'USD';
    });
  }

  Future<void> _save() async {
    final api = SessionScope.read(context).api;
    setState(() { _busy = true; _error = null; });
    try {
      final d = await api.patch('profile', {
        'headline': _headline.text.trim(), 'bio': _bio.text.trim(), 'city_id': _city?['id'],
        'category_ids': _cats.toList(), 'skills': _skills, 'show_phone': _showPhone,
        'open_to_work': _openToWork, 'is_tradesperson': _trades, 'is_freelancer': _freelance,
        'lat': _lat, 'lng': _lng, 'service_radius_km': _radius.round(),
        'hourly_rate': int.tryParse(_rate.text.trim()), 'rate_currency': _rateCurrency,
      });
      _fill(d as Map<String, dynamic>);
      if (mounted) toast(context, 'انحفظ ملفك.');
    } on ApiError catch (e) {
      setState(() => _error = e);
      if (mounted) toastError(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _photo() async {
    final api = SessionScope.read(context).api;
    final img = await ImagePicker().pickImage(source: ImageSource.gallery, maxWidth: 800, imageQuality: 85);
    if (img == null || !mounted) return;
    final bytes = await img.readAsBytes();
    if (!mounted) return;
    final d = await busy(context, () => api.patchFile('profile', 'photo', bytes, img.name), done: 'تغيّرت الصورة.');
    if (d != null) setState(() => p!['photo'] = d['photo']);
  }

  Widget _catChips(String kind) {
    final cats = SessionScope.of(context).catalog?.ofKind(kind) ?? [];
    return Wrap(spacing: 6, runSpacing: 6, children: [
      for (final c in cats)
        FilterChip(
          label: Text('${c['name']}'),
          selected: _cats.contains(c['id']),
          onSelected: (v) => setState(() => v ? _cats.add(c['id'] as int) : _cats.remove(c['id'])),
        ),
    ]);
  }

  Widget _switchCard(IconData icon, Color color, Color bg, String title, String sub, bool value, ValueChanged<bool> onChanged,
          List<Widget> children) =>
      Panel(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            IconTile(icon, size: 42, color: color, background: bg),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(title, style: const TextStyle(fontWeight: FontWeight.w800)),
                Text(sub, style: const TextStyle(color: BrandColors.textMuted, fontSize: 12.5)),
              ]),
            ),
            Switch(value: value, onChanged: onChanged),
          ]),
          if (value) ...[const SizedBox(height: 12), ...children],
        ]),
      );

  @override
  Widget build(BuildContext context) {
    if (p == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('ملفي')),
        body: _loadError != null ? ErrorRetry(error: _loadError!, onRetry: _load) : const Center(child: CircularProgressIndicator()),
      );
    }
    final catalog = SessionScope.of(context).catalog;
    return Scaffold(
      appBar: AppBar(title: const Text('ملفي')),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(16, 4, 16, 110),
        children: [
          Center(
            child: Stack(children: [
              Avatar(url: p!['photo'], name: '${p!['name']}', size: 96),
              PositionedDirectional(
                end: 0,
                bottom: 0,
                child: IconButton.filled(icon: const Icon(Icons.photo_camera_rounded, size: 18), onPressed: _photo),
              ),
            ]),
          ),
          const SizedBox(height: 6),
          Center(child: Text('اكتمال الملف ${p!['completeness']}%', style: const TextStyle(color: BrandColors.textMuted))),
          const SizedBox(height: 16),
          TextField(
            controller: _headline,
            decoration: InputDecoration(labelText: 'المسمى', hintText: 'مثلاً: محاسب بخبرة 5 سنين', errorText: _error?.field('headline')),
          ),
          const SizedBox(height: 12),
          PickerField(
            label: 'المدينة',
            value: _city?['name'],
            icon: Icons.place_rounded,
            onTap: () async {
              final r = await pickFrom(context, 'مدينتك', catalog?.cities ?? [], sub: (m) => '${m['governorate']}');
              if (r != null) setState(() => _city = r);
            },
          ),
          const SizedBox(height: 12),
          TextField(controller: _bio, maxLines: 4, decoration: const InputDecoration(labelText: 'نبذة عنك', alignLabelWithHint: true)),
          const SizedBox(height: 12),
          TagsField(tags: _skills, onChanged: (t) => setState(() => _skills = t), max: 40),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('إظهار رقمي للناس'),
            subtitle: const Text('الشركات اللي قدّمت عندها بتشوفو دايماً.'),
            value: _showPhone,
            onChanged: (v) => setState(() => _showPhone = v),
          ),
          const SectionHeader('شو بتشتغل؟'),
          _switchCard(Icons.work_rounded, BrandColors.jobs, BrandColors.jobsBg, 'عم دوّر على وظيفة', 'منبعتلك الوظائف الجديدة بمجالك',
              _openToWork, (v) => setState(() => _openToWork = v), [const Text('المجالات:'), const SizedBox(height: 6), _catChips('job')]),
          const SizedBox(height: 10),
          _switchCard(Icons.handyman_rounded, BrandColors.trades, BrandColors.tradesBg, 'حرفي', 'الناس القريبين منك بيطلبوك',
              _trades, (v) => setState(() => _trades = v), [
            _catChips('trade'),
            if (_error?.field('category_id') != null)
              Text(_error!.field('category_id')!, style: const TextStyle(color: BrandColors.danger)),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              icon: Icon(_lat == null ? Icons.add_location_alt_rounded : Icons.edit_location_alt_rounded),
              label: Text(_lat == null ? 'حدّد مكان شغلك' : 'الموقع محدد (${_lat!.toStringAsFixed(3)}, ${_lng!.toStringAsFixed(3)})'),
              onPressed: () async {
                final r = await Navigator.push<LatLng>(context,
                    MaterialPageRoute(builder: (_) => MapPickScreen(initial: _lat == null ? null : LatLng(_lat!, _lng!), title: 'مكان شغلك')));
                if (r != null) setState(() { _lat = r.latitude; _lng = r.longitude; });
              },
            ),
            if (_error?.field('lat') != null) Text(_error!.field('lat')!, style: const TextStyle(color: BrandColors.danger)),
            const SizedBox(height: 8),
            Text('بشتغل لحد ${_radius.round()} كم من مكاني'),
            Slider(value: _radius, min: 1, max: 50, divisions: 49, onChanged: (v) => setState(() => _radius = v)),
          ]),
          const SizedBox(height: 10),
          _switchCard(Icons.laptop_mac_rounded, BrandColors.freelance, BrandColors.freelanceBg, 'مستقل (فريلانس)', 'بتقدّم عروض عالمشاريع',
              _freelance, (v) => setState(() => _freelance = v), [
            _catChips('freelance'),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(child: TextField(controller: _rate, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'سعرك بالساعة (اختياري)'))),
              const SizedBox(width: 8),
              DropdownButton<String>(
                value: _rateCurrency,
                items: const [DropdownMenuItem(value: 'USD', child: Text('\$')), DropdownMenuItem(value: 'SYP', child: Text('ل.س'))],
                onChanged: (v) => setState(() => _rateCurrency = v!),
              ),
            ]),
          ]),
          SectionHeader('الخبرات', action: 'إضافة', onAction: () => _experienceForm()),
          for (final e in (p!['experiences'] as List).cast<Map<String, dynamic>>())
            Card(
              child: ListTile(
                leading: const Icon(Icons.work_history_rounded),
                title: Text('${e['title']} — ${e['company_name']}'),
                subtitle: Text('${dateOnly(e['start_date'])} ← ${e['end_date'] == null ? 'لهلق' : dateOnly(e['end_date'])}'),
                trailing: IconButton(icon: const Icon(Icons.delete_outline_rounded), onPressed: () => _delete('experiences', e['id'])),
              ),
            ),
          SectionHeader('الدراسة', action: 'إضافة', onAction: _educationForm),
          for (final e in (p!['educations'] as List).cast<Map<String, dynamic>>())
            Card(
              child: ListTile(
                leading: const Icon(Icons.school_rounded),
                title: Text('${e['degree_label']} — ${e['school']}'),
                subtitle: Text('${e['field'] ?? ''} ${e['end_year'] ?? ''}'),
                trailing: IconButton(icon: const Icon(Icons.delete_outline_rounded), onPressed: () => _delete('educations', e['id'])),
              ),
            ),
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
          child: FilledButton(onPressed: _busy ? null : _save, child: const Text('حفظ الملف')),
        ),
      ),
    );
  }

  Future<void> _reloadProfile() async {
    final d = await SessionScope.read(context).api.get('profile');
    if (mounted) setState(() => p = {...p!, 'experiences': d['experiences'], 'educations': d['educations'], 'completeness': d['completeness']});
  }

  Future<void> _delete(String what, dynamic id) async {
    if (!await confirm(context, 'تحذف هالسطر؟', ok: 'حذف', danger: true)) return;
    if (!mounted) return;
    await busy(context, () => SessionScope.read(context).api.delete('profile/$what/$id'));
    _reloadProfile();
  }

  Future<void> _experienceForm() async {
    final title = TextEditingController(), company = TextEditingController(), desc = TextEditingController();
    DateTime? start, end;
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => StatefulBuilder(
        builder: (c, set) => Padding(
          padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const Text('خبرة جديدة', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
            const SizedBox(height: 12),
            TextField(controller: title, decoration: const InputDecoration(labelText: 'المسمى')),
            const SizedBox(height: 10),
            TextField(controller: company, decoration: const InputDecoration(labelText: 'الشركة أو الجهة')),
            const SizedBox(height: 10),
            Row(children: [
              Expanded(
                child: OutlinedButton(
                  onPressed: () async {
                    final d = await showDatePicker(context: c, firstDate: DateTime(1970), lastDate: DateTime.now(), initialDate: DateTime(2020));
                    set(() => start = d);
                  },
                  child: Text(start == null ? 'من' : '${start!.year}/${start!.month}'),
                ),
              ),
              const SizedBox(width: 8),
              Expanded(
                child: OutlinedButton(
                  onPressed: () async {
                    final d = await showDatePicker(context: c, firstDate: start ?? DateTime(1970), lastDate: DateTime.now());
                    set(() => end = d);
                  },
                  child: Text(end == null ? 'لهلق' : '${end!.year}/${end!.month}'),
                ),
              ),
            ]),
            const SizedBox(height: 10),
            TextField(controller: desc, maxLines: 3, decoration: const InputDecoration(labelText: 'شو كنت تعمل (اختياري)')),
            const SizedBox(height: 14),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('إضافة')),
          ]),
        ),
      ),
    );
    if (ok != true || !mounted) return;
    if (start == null || title.text.trim().isEmpty || company.text.trim().isEmpty) {
      toast(context, 'المسمى والجهة وتاريخ البداية مطلوبين.');
      return;
    }
    String d(DateTime x) => '${x.year}-${x.month.toString().padLeft(2, '0')}-${x.day.toString().padLeft(2, '0')}';
    final r = await busy(context, () => SessionScope.read(context).api.post('profile/experiences', {
      'title': title.text.trim(), 'company_name': company.text.trim(), 'description': desc.text.trim(),
      'start_date': d(start!), 'end_date': end == null ? null : d(end!),
    }));
    if (r != null) _reloadProfile();
  }

  Future<void> _educationForm() async {
    final school = TextEditingController(), field = TextEditingController(), year = TextEditingController();
    String degree = 'bachelor';
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => StatefulBuilder(
        builder: (c, set) => Padding(
          padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const Text('دراسة جديدة', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(
              initialValue: degree,
              decoration: const InputDecoration(labelText: 'الشهادة'),
              items: const [
                DropdownMenuItem(value: 'secondary', child: Text('ثانوية')),
                DropdownMenuItem(value: 'institute', child: Text('معهد')),
                DropdownMenuItem(value: 'bachelor', child: Text('إجازة جامعية')),
                DropdownMenuItem(value: 'master', child: Text('ماجستير')),
                DropdownMenuItem(value: 'phd', child: Text('دكتوراه')),
                DropdownMenuItem(value: 'course', child: Text('دورة / شهادة')),
              ],
              onChanged: (v) => set(() => degree = v!),
            ),
            const SizedBox(height: 10),
            TextField(controller: school, decoration: const InputDecoration(labelText: 'الجامعة أو المعهد')),
            const SizedBox(height: 10),
            TextField(controller: field, decoration: const InputDecoration(labelText: 'الاختصاص')),
            const SizedBox(height: 10),
            TextField(controller: year, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'سنة التخرج')),
            const SizedBox(height: 14),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('إضافة')),
          ]),
        ),
      ),
    );
    if (ok != true || !mounted) return;
    if (school.text.trim().isEmpty) {
      toast(context, 'اكتب اسم الجامعة أو المعهد.');
      return;
    }
    final r = await busy(context, () => SessionScope.read(context).api.post('profile/educations', {
      'school': school.text.trim(), 'degree': degree, 'field': field.text.trim(), 'end_year': int.tryParse(year.text.trim()),
    }));
    if (r != null) _reloadProfile();
  }
}
