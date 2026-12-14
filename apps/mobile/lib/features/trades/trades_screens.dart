import 'package:flutter/material.dart';
import 'package:latlong2/latlong.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';
import '../../widgets/common.dart';
import '../../widgets/map_pick.dart';
import '../account/public_profile_screen.dart';

IconData materialIcon(String? name) => switch (name) {
  'plumbing' => Icons.plumbing_rounded,
  'electrical_services' => Icons.electrical_services_rounded,
  'format_paint' => Icons.format_paint_rounded,
  'carpenter' => Icons.carpenter_rounded,
  'hardware' => Icons.hardware_rounded,
  'ac_unit' => Icons.ac_unit_rounded,
  'grid_on' => Icons.grid_on_rounded,
  'solar_power' => Icons.solar_power_rounded,
  'kitchen' => Icons.kitchen_rounded,
  'cleaning_services' => Icons.cleaning_services_rounded,
  'local_shipping' => Icons.local_shipping_rounded,
  'yard' => Icons.yard_rounded,
  'construction' => Icons.construction_rounded,
  'car_repair' => Icons.car_repair_rounded,
  'checkroom' => Icons.checkroom_rounded,
  'brush' => Icons.brush_rounded,
  'code' => Icons.code_rounded,
  'phone_android' => Icons.phone_android_rounded,
  'edit_note' => Icons.edit_note_rounded,
  'translate' => Icons.translate_rounded,
  'trending_up' => Icons.trending_up_rounded,
  'movie' => Icons.movie_rounded,
  'photo_camera' => Icons.photo_camera_rounded,
  'architecture' => Icons.architecture_rounded,
  'lightbulb' => Icons.lightbulb_rounded,
  'keyboard' => Icons.keyboard_rounded,
  'cast_for_education' => Icons.cast_for_education_rounded,
  _ => Icons.handyman_rounded,
};

class TradesScreen extends StatefulWidget {
  const TradesScreen({super.key});

  @override
  State<TradesScreen> createState() => _TradesScreenState();
}

class _TradesScreenState extends State<TradesScreen> {
  final _mine = GlobalKey<PagedListState>();

  @override
  Widget build(BuildContext context) {
    final catalog = SessionScope.of(context).catalog;
    final trades = catalog?.ofKind('trade') ?? [];
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(
          title: const Text('الحرفيين'),
          bottom: const TabBar(tabs: [Tab(text: 'لاقيلي حرفي'), Tab(text: 'طلباتي'), Tab(text: 'أنا حرفي')]),
        ),
        floatingActionButton: FloatingActionButton.extended(
          icon: const Icon(Icons.add_rounded),
          label: const Text('اطلب خدمة'),
          onPressed: () async {
            await Navigator.push(context, MaterialPageRoute(builder: (_) => const NewRequestScreen()));
            _mine.currentState?.reload();
          },
        ),
        body: TabBarView(children: [
          GridView.builder(
            padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
            gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 3, mainAxisSpacing: 10, crossAxisSpacing: 10, childAspectRatio: .95),
            itemCount: trades.length,
            itemBuilder: (c, i) => Panel(
              padding: const EdgeInsets.all(10),
              onTap: () => Navigator.push(c, MaterialPageRoute(builder: (_) => ProsNearbyScreen(category: trades[i]))),
              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                IconTile(materialIcon(trades[i]['icon']), size: 46, color: BrandColors.trades, background: BrandColors.tradesBg),
                const SizedBox(height: 8),
                Text('${trades[i]['name']}', textAlign: TextAlign.center, maxLines: 2, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
              ]),
            ),
          ),
          PagedList(
            key: _mine,
            path: 'requests',
            empty: const EmptyState(icon: Icons.home_repair_service_rounded, title: 'ما طلبت شي لسا', body: 'اطلب خدمة والحرفيين القريبين منك رح يبعتولك أسعار.'),
            itemBuilder: (c, r, reload) => RequestCard(r: r, onChanged: reload),
          ),
          const _ProTab(),
        ]),
      ),
    );
  }
}

class _ProTab extends StatefulWidget {
  const _ProTab();

  @override
  State<_ProTab> createState() => _ProTabState();
}

class _ProTabState extends State<_ProTab> {
  bool _working = false;

  @override
  Widget build(BuildContext context) => Column(children: [
    Padding(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
      child: SegmentedButton<bool>(
        segments: const [ButtonSegment(value: false, label: Text('طلبات قريبة')), ButtonSegment(value: true, label: Text('شغلي'))],
        selected: {_working},
        onSelectionChanged: (v) => setState(() => _working = v.first),
      ),
    ),
    Expanded(
      child: _working
          ? PagedList(
              key: const ValueKey('working'),
              path: 'requests/working',
              empty: const EmptyState(icon: Icons.engineering_rounded, title: 'ما في شغل محجوز إلك لسا'),
              itemBuilder: (c, r, reload) => RequestCard(r: r, onChanged: reload),
            )
          : _Available(key: const ValueKey('available')),
    ),
  ]);
}

class _Available extends StatelessWidget {
  const _Available({super.key});

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Loader<ApiPage<Map<String, dynamic>>?>(
      load: () async {
        try {
          return await api.page('requests/available');
        } on ApiError catch (e) {
          if (e.code == 'not_tradesperson') return null;
          rethrow;
        }
      },
      builder: (context, page, reload) => page == null
          ? ListView(children: const [
              SizedBox(height: 60),
              EmptyState(
                icon: Icons.handyman_rounded,
                title: 'إنت حرفي؟',
                body: 'من "حسابي ← تعديل ملفي" فعّل "حرفي"، اختار حرفتك وحدّد مكان شغلك، وبتوصلك طلبات الناس القريبين.',
              ),
            ])
          : page.items.isEmpty
              ? ListView(children: const [SizedBox(height: 60), EmptyState(icon: Icons.inbox_rounded, title: 'ما في طلبات قريبة هلق', body: 'رح يوصلك إشعار أول ما حدا يطلب.')])
              : ListView.separated(
                  padding: const EdgeInsets.fromLTRB(16, 8, 16, 96),
                  itemCount: page.items.length,
                  separatorBuilder: (_, _) => const SizedBox(height: 10),
                  itemBuilder: (c, i) => RequestCard(r: page.items[i], onChanged: reload),
                ),
    );
  }
}

class RequestCard extends StatelessWidget {
  const RequestCard({super.key, required this.r, this.onChanged});

  final Map<String, dynamic> r;
  final VoidCallback? onChanged;

  @override
  Widget build(BuildContext context) {
    final cat = r['category'] as Map<String, dynamic>;
    final quotes = r['quotes'] as List?;
    return Panel(
      onTap: () async {
        await Navigator.push(context, MaterialPageRoute(builder: (_) => RequestDetailScreen(id: r['id'] as int)));
        onChanged?.call();
      },
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        IconTile(materialIcon(cat['icon']), size: 44, color: BrandColors.trades, background: BrandColors.tradesBg),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('${r['title']}', style: const TextStyle(fontWeight: FontWeight.w800)),
            Text([cat['name'], if (r['city'] != null) r['city']['name'], if (r['distance_km'] != null) '${r['distance_km']} كم'].join(' · '),
                style: const TextStyle(color: BrandColors.textMuted, fontSize: 13)),
            const SizedBox(height: 6),
            Wrap(spacing: 6, runSpacing: 6, children: [
              statusPill('${r['status']}', '${r['status_label']}'),
              if (quotes != null && r['status'] == 'open') Pill('${quotes.length} عرض', icon: Icons.local_offer_rounded),
              if (r['my_quote'] != null) Pill('عرضك: ${money(r['my_quote']['price'] as num, '${r['my_quote']['currency']}')}'),
              if (r['budget'] != null) Pill('الميزانية ${money(r['budget'] as num, '${r['currency']}')}'),
            ]),
          ]),
        ),
        Text(ago(r['created_at']), style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
      ]),
    );
  }
}

class ProsNearbyScreen extends StatefulWidget {
  const ProsNearbyScreen({super.key, required this.category});

  final Map<String, dynamic> category;

  @override
  State<ProsNearbyScreen> createState() => _ProsNearbyScreenState();
}

class _ProsNearbyScreenState extends State<ProsNearbyScreen> {
  LatLng? _at;
  bool _usingGps = false;

  @override
  void initState() {
    super.initState();
    _locate();
  }

  Future<void> _locate() async {
    final p = await currentPosition();
    if (mounted) setState(() { _at = p ?? damascus; _usingGps = p != null; });
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: Text('${widget.category['name']} قريب منك')),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.campaign_rounded),
        label: const Text('اطلب من الكل'),
        onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => NewRequestScreen(category: widget.category, at: _at))),
      ),
      body: _at == null
          ? const Center(child: CircularProgressIndicator())
          : Column(children: [
              ListTile(
                leading: Icon(_usingGps ? Icons.my_location_rounded : Icons.location_city_rounded),
                title: Text(_usingGps ? 'حسب موقعك الحالي' : 'حول دمشق (ما قدرنا نعرف موقعك)'),
                trailing: TextButton(
                  child: const Text('غيّر'),
                  onPressed: () async {
                    final r = await Navigator.push<LatLng>(context, MaterialPageRoute(builder: (_) => MapPickScreen(initial: _at)));
                    if (r != null) setState(() { _at = r; _usingGps = true; });
                  },
                ),
              ),
              Expanded(
                child: Loader<List>(
                  key: ValueKey(_at),
                  load: () async => (await api.get('pros', {
                    'lat': _at!.latitude, 'lng': _at!.longitude, 'category': widget.category['id'], 'radius': 25,
                  })) as List,
                  builder: (context, pros, reload) => pros.isEmpty
                      ? ListView(children: const [
                          SizedBox(height: 60),
                          EmptyState(icon: Icons.person_search_rounded, title: 'ما لقينا حرفيين قريبين', body: 'اطلب خدمة وبنبعت طلبك لأي حرفي بيشتغل بمنطقتك.'),
                        ])
                      : ListView.separated(
                          padding: const EdgeInsets.fromLTRB(16, 0, 16, 96),
                          itemCount: pros.length,
                          separatorBuilder: (_, _) => const SizedBox(height: 10),
                          itemBuilder: (c, i) {
                            final p = pros[i] as Map<String, dynamic>;
                            return Panel(
                              onTap: () => Navigator.push(c, MaterialPageRoute(builder: (_) => PublicProfileScreen(userId: p['id'] as int))),
                              child: Row(children: [
                                Avatar(url: p['photo'], name: '${p['name']}'),
                                const SizedBox(width: 12),
                                Expanded(
                                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                    Text('${p['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                                    Text('${p['headline']}', maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(color: BrandColors.textMuted)),
                                    const SizedBox(height: 4),
                                    Wrap(spacing: 6, children: [
                                      Pill('${p['distance_km']} كم', icon: Icons.near_me_rounded),
                                      Pill(stars(p['rating'] as num?), color: BrandColors.trades, background: BrandColors.tradesBg),
                                      if ((p['done'] as int) > 0) Pill('${p['done']} شغلة'),
                                    ]),
                                  ]),
                                ),
                                if (p['phone'] != null)
                                  IconButton.filledTonal(icon: const Icon(Icons.call_rounded), onPressed: () => call(c, '${p['phone']}')),
                              ]),
                            );
                          },
                        ),
                ),
              ),
            ]),
    );
  }
}

class NewRequestScreen extends StatefulWidget {
  const NewRequestScreen({super.key, this.category, this.at});

  final Map<String, dynamic>? category;
  final LatLng? at;

  @override
  State<NewRequestScreen> createState() => _NewRequestScreenState();
}

class _NewRequestScreenState extends State<NewRequestScreen> {
  late Map<String, dynamic>? _category = widget.category;
  late LatLng? _at = widget.at;
  Map<String, dynamic>? _city;
  final _title = TextEditingController(), _desc = TextEditingController(), _address = TextEditingController(), _budget = TextEditingController();
  bool _asap = true, _busy = false;
  DateTime? _when;
  ApiError? _error;

  Future<void> _send() async {
    if (_at == null) {
      toast(context, 'حدّد الموقع عالخريطة.');
      return;
    }
    final api = SessionScope.read(context).api;
    setState(() { _busy = true; _error = null; });
    try {
      final r = await api.post('requests', {
        'category_id': _category?['id'], 'title': _title.text.trim(), 'description': _desc.text.trim(),
        'lat': _at!.latitude, 'lng': _at!.longitude, 'address': _address.text.trim(), 'city_id': _city?['id'],
        'when': _asap ? 'asap' : 'scheduled', 'preferred_date': _asap ? null : _when?.toUtc().toIso8601String(),
        'budget': int.tryParse(_budget.text.trim()),
      });
      if (!mounted) return;
      toast(context, 'وصل طلبك للحرفيين القريبين. استنى عروضهن.');
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => RequestDetailScreen(id: r['id'] as int)));
    } on ApiError catch (e) {
      setState(() => _error = e);
      if (mounted) toastError(context, e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final catalog = SessionScope.of(context).catalog;
    return Scaffold(
      appBar: AppBar(title: const Text('اطلب خدمة')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          PickerField(
            label: 'شو الحرفة؟',
            value: _category?['name'],
            icon: Icons.handyman_rounded,
            error: _error?.field('category_id'),
            onTap: () async {
              final r = await pickFrom(context, 'الحرفة', catalog?.ofKind('trade') ?? []);
              if (r != null) setState(() => _category = r);
            },
          ),
          const SizedBox(height: 12),
          TextField(controller: _title, decoration: InputDecoration(labelText: 'شو المطلوب باختصار', hintText: 'مثلاً: تسريب تحت المجلى', errorText: _error?.field('title'))),
          const SizedBox(height: 12),
          TextField(controller: _desc, maxLines: 3, decoration: const InputDecoration(labelText: 'تفاصيل (اختياري)', alignLabelWithHint: true)),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            icon: Icon(_at == null ? Icons.add_location_alt_rounded : Icons.check_circle_rounded),
            label: Text(_at == null ? 'حدّد المكان عالخريطة' : 'المكان محدد · غيّر'),
            onPressed: () async {
              final r = await Navigator.push<LatLng>(context, MaterialPageRoute(builder: (_) => MapPickScreen(initial: _at, title: 'وين الشغل؟')));
              if (r != null) setState(() => _at = r);
            },
          ),
          if (_error?.field('lat') != null) Text(_error!.field('lat')!, style: const TextStyle(color: BrandColors.danger)),
          const SizedBox(height: 12),
          PickerField(
            label: 'المدينة (اختياري)',
            value: _city?['name'],
            onTap: () async {
              final r = await pickFrom(context, 'المدينة', catalog?.cities ?? [], sub: (m) => '${m['governorate']}');
              if (r != null) setState(() => _city = r);
            },
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _address,
            decoration: const InputDecoration(labelText: 'العنوان بالتفصيل', helperText: 'بيشوفو بس الحرفي اللي بتختارو'),
          ),
          const SizedBox(height: 16),
          SegmentedButton<bool>(
            segments: const [ButtonSegment(value: true, label: Text('بأسرع وقت')), ButtonSegment(value: false, label: Text('بموعد'))],
            selected: {_asap},
            onSelectionChanged: (v) => setState(() => _asap = v.first),
          ),
          if (!_asap) ...[
            const SizedBox(height: 10),
            PickerField(
              label: 'الموعد',
              value: _when == null ? null : dateTime(_when!.toIso8601String()),
              icon: Icons.event_rounded,
              error: _error?.field('preferred_date'),
              onTap: () async {
                final d = await showDatePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 60)));
                if (d == null || !context.mounted) return;
                final t = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 10, minute: 0));
                if (t != null) setState(() => _when = DateTime(d.year, d.month, d.day, t.hour, t.minute));
              },
            ),
          ],
          const SizedBox(height: 12),
          TextField(controller: _budget, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'ميزانيتك التقريبية بالليرة (اختياري)')),
          const SizedBox(height: 20),
          FilledButton(onPressed: _busy ? null : _send, child: const Text('ابعت الطلب')),
          const SizedBox(height: 8),
          const Text('الدفع كاش بينك وبين الحرفي بعد ما يخلص الشغل.', textAlign: TextAlign.center, style: TextStyle(color: BrandColors.textMuted, fontSize: 12)),
        ],
      ),
    );
  }
}

class RequestDetailScreen extends StatefulWidget {
  const RequestDetailScreen({super.key, required this.id});

  final int id;

  @override
  State<RequestDetailScreen> createState() => _RequestDetailScreenState();
}

class _RequestDetailScreenState extends State<RequestDetailScreen> {
  int _v = 0;

  Future<void> _do(String action, [Map<String, dynamic>? body, String? done]) async {
    final api = SessionScope.read(context).api;
    final r = await busy(context, () => api.post('requests/${widget.id}/$action', body), done: done);
    if (r != null) setState(() => _v++);
  }

  Future<void> _quote(Map<String, dynamic>? mine) async {
    final price = TextEditingController(text: mine?['price']?.toString() ?? '');
    final eta = TextEditingController(text: mine?['eta'] ?? '');
    final msg = TextEditingController(text: mine?['message'] ?? '');
    final ok = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (c) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const Text('عرض سعرك', style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          const SizedBox(height: 12),
          TextField(controller: price, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'السعر بالليرة')),
          const SizedBox(height: 10),
          TextField(controller: eta, decoration: const InputDecoration(labelText: 'إيمتى بتقدر تجي؟', hintText: 'اليوم العصر')),
          const SizedBox(height: 10),
          TextField(controller: msg, maxLines: 2, decoration: const InputDecoration(labelText: 'رسالة للزبون (اختياري)')),
          const SizedBox(height: 14),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('ابعت العرض')),
        ]),
      ),
    );
    if (ok != true || !mounted) return;
    await _do('quote', {'price': int.tryParse(price.text.trim()) ?? 0, 'eta': eta.text.trim(), 'message': msg.text.trim()}, 'انبعت عرضك.');
  }

  Future<void> _review() async {
    final r = await askRating(context, 'قيّم الشغل');
    if (r != null) await _do('review', {'rating': r.$1, 'comment': r.$2}, 'شكراً عالتقييم!');
  }

  @override
  Widget build(BuildContext context) {
    final api = SessionScope.of(context).api;
    return Scaffold(
      appBar: AppBar(title: const Text('طلب الخدمة')),
      body: Loader<Map<String, dynamic>>(
        key: ValueKey(_v),
        load: () async => (await api.get('requests/${widget.id}')) as Map<String, dynamic>,
        builder: (context, r, reload) {
          final mine = r['is_mine'] == true;
          final status = '${r['status']}';
          final pro = r['pro'] as Map<String, dynamic>?;
          final isPro = pro != null && pro['id'] == SessionScope.read(context).user?['id'];
          final myQuote = r['my_quote'] as Map<String, dynamic>?;
          final quotes = ((r['quotes'] as List?) ?? []).cast<Map<String, dynamic>>();
          return ListView(
            padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
            children: [
              Panel(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    IconTile(materialIcon(r['category']['icon']), color: BrandColors.trades, background: BrandColors.tradesBg),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('${r['title']}', style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
                        Text('${r['category']['name']}', style: const TextStyle(color: BrandColors.textMuted)),
                      ]),
                    ),
                    statusPill(status, '${r['status_label']}'),
                  ]),
                  const Divider(height: 22),
                  if ('${r['description']}'.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text('${r['description']}')),
                  InfoRow(Icons.schedule_rounded, r['when'] == 'asap' ? 'بأسرع وقت' : 'الموعد: ${dateTime(r['preferred_date'])}'),
                  if (r['city'] != null) InfoRow(Icons.location_city_rounded, '${r['city']['name']}'),
                  if (r['distance_km'] != null) InfoRow(Icons.near_me_rounded, 'بعيد عنك ${r['distance_km']} كم'),
                  if (r['address'] != null && '${r['address']}'.isNotEmpty) InfoRow(Icons.home_rounded, '${r['address']}'),
                  if (r['budget'] != null) InfoRow(Icons.payments_rounded, 'الميزانية: ${money(r['budget'] as num, '${r['currency']}')}'),
                  InfoRow(Icons.person_rounded, 'الزبون: ${r['customer']['name']}'),
                  if (r['address'] != null)
                    TextButton.icon(
                      icon: const Icon(Icons.map_rounded),
                      label: const Text('افتح المكان بالخريطة'),
                      onPressed: () => openLink(context, 'https://www.openstreetmap.org/?mlat=${r['lat']}&mlon=${r['lng']}#map=17/${r['lat']}/${r['lng']}'),
                    ),
                ]),
              ),
              if (pro != null) ...[
                const SectionHeader('الحرفي'),
                Panel(
                  child: Row(children: [
                    Avatar(url: pro['photo'], name: '${pro['name']}'),
                    const SizedBox(width: 12),
                    Expanded(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text('${pro['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                        Text('${stars(pro['rating'] as num?)} · ${pro['done']} شغلة', style: const TextStyle(color: BrandColors.textMuted)),
                        if (r['accepted_quote'] != null)
                          Text('السعر المتفق عليه: ${money(r['accepted_quote']['price'] as num, '${r['accepted_quote']['currency']}')}',
                              style: const TextStyle(fontWeight: FontWeight.w700, color: BrandColors.forest)),
                      ]),
                    ),
                    if (pro['phone'] != null) IconButton.filledTonal(icon: const Icon(Icons.call_rounded), onPressed: () => call(context, '${pro['phone']}')),
                  ]),
                ),
              ],
              if (isPro && r['customer']['phone'] != null) ...[
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  icon: const Icon(Icons.call_rounded),
                  label: Text('اتصل بالزبون ${r['customer']['phone']}'),
                  onPressed: () => call(context, '${r['customer']['phone']}'),
                ),
              ],
              if (mine && status == 'open') ...[
                SectionHeader('العروض (${quotes.length})'),
                if (quotes.isEmpty)
                  const Panel(child: Text('لسا ما وصلت عروض. رح يوصلك إشعار.', style: TextStyle(color: BrandColors.textMuted))),
                for (final q in quotes)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Panel(
                      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Row(children: [
                          Avatar(url: q['pro']['photo'], name: '${q['pro']['name']}', size: 40),
                          const SizedBox(width: 10),
                          Expanded(
                            child: InkWell(
                              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => PublicProfileScreen(userId: q['pro']['id'] as int))),
                              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                                Text('${q['pro']['name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                                Text('${stars(q['pro']['rating'] as num?)} · ${q['pro']['done']} شغلة', style: const TextStyle(color: BrandColors.textMuted, fontSize: 12)),
                              ]),
                            ),
                          ),
                          Text(money(q['price'] as num, '${q['currency']}'), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16, color: BrandColors.forest)),
                        ]),
                        if ('${q['eta']}'.isNotEmpty) InfoRow(Icons.schedule_rounded, '${q['eta']}'),
                        if ('${q['message']}'.isNotEmpty) InfoRow(Icons.chat_bubble_outline_rounded, '${q['message']}'),
                        const SizedBox(height: 8),
                        FilledButton(
                          style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(44)),
                          onPressed: () async {
                            if (!await confirm(context, 'تختار ${q['pro']['name']}؟', body: 'باقي العروض رح تنرفض، وبيصير فيكن تتصلوا ببعض.', ok: 'اختيار')) return;
                            await _do('accept', {'quote_id': q['id']}, 'تم! اتصل بالحرفي لتتفقوا عالتفاصيل.');
                          },
                          child: const Text('اختار هالعرض'),
                        ),
                      ]),
                    ),
                  ),
              ],
              if (!mine && !isPro && status == 'open') ...[
                const SizedBox(height: 16),
                if (myQuote != null && myQuote['status'] == 'pending')
                  Panel(
                    child: Row(children: [
                      Expanded(child: Text('عرضك: ${money(myQuote['price'] as num, '${myQuote['currency']}')}', style: const TextStyle(fontWeight: FontWeight.w800))),
                      TextButton(onPressed: () => _quote(myQuote), child: const Text('عدّل')),
                      TextButton(onPressed: () => _do('withdraw-quote', null, 'انسحب عرضك.'), child: const Text('اسحب')),
                    ]),
                  )
                else
                  FilledButton.icon(icon: const Icon(Icons.local_offer_rounded), label: const Text('ابعت عرض سعر'), onPressed: () => _quote(null)),
              ],
              const SizedBox(height: 16),
              if (isPro && status == 'assigned') FilledButton(onPressed: () => _do('start', null, 'بالتوفيق!'), child: const Text('بلّشت الشغل')),
              if (mine && (status == 'assigned' || status == 'in_progress'))
                FilledButton(
                  onPressed: () async {
                    if (await confirm(context, 'خلص الشغل؟', body: 'أكّد بس بعد ما يخلص الحرفي وتدفعلو.', ok: 'خلص')) await _do('complete', null, 'يعطيكن العافية!');
                  },
                  child: const Text('الشغل خلص'),
                ),
              if (mine && status == 'done' && r['review'] == null) FilledButton.icon(icon: const Icon(Icons.star_rounded), label: const Text('قيّم الحرفي'), onPressed: _review),
              if (r['review'] != null)
                Panel(child: Text('تقييمك: ${'★' * (r['review']['rating'] as int)}  ${r['review']['comment'] ?? ''}')),
              if (mine && (status == 'open' || status == 'assigned')) ...[
                const SizedBox(height: 10),
                TextButton(
                  style: TextButton.styleFrom(foregroundColor: BrandColors.danger),
                  onPressed: () async {
                    final reason = await askText(context, 'ليش بدك تلغي؟', required: false);
                    if (reason != null) await _do('cancel', {'reason': reason}, 'انلغى الطلب.');
                  },
                  child: const Text('إلغاء الطلب'),
                ),
              ],
            ],
          );
        },
      ),
    );
  }
}
