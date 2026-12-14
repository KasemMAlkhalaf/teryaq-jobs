import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../core/api.dart';
import '../core/session.dart';
import '../core/theme.dart';

void toast(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}

void toastError(BuildContext context, Object e) => toast(context, e is ApiError ? e.message : 'صار خطأ، جرّب كمان مرة.');

Future<bool> confirm(BuildContext context, String title, {String? body, String ok = 'تأكيد', bool danger = false}) async {
  final r = await showDialog<bool>(
    context: context,
    builder: (c) => AlertDialog(
      title: Text(title),
      content: body == null ? null : Text(body),
      actions: [
        TextButton(onPressed: () => Navigator.pop(c, false), child: const Text('رجوع')),
        FilledButton(
          style: FilledButton.styleFrom(minimumSize: const Size(96, 44), backgroundColor: danger ? BrandColors.danger : null),
          onPressed: () => Navigator.pop(c, true),
          child: Text(ok),
        ),
      ],
    ),
  );
  return r ?? false;
}

/// Asks for a line of text (a reason, a note).
Future<String?> askText(BuildContext context, String title, {String hint = '', bool required = true}) async {
  final ctl = TextEditingController();
  final r = await showDialog<String>(
    context: context,
    builder: (c) => AlertDialog(
      title: Text(title),
      content: TextField(controller: ctl, autofocus: true, maxLines: 3, decoration: InputDecoration(hintText: hint)),
      actions: [
        TextButton(onPressed: () => Navigator.pop(c), child: const Text('رجوع')),
        FilledButton(
          style: FilledButton.styleFrom(minimumSize: const Size(96, 44)),
          onPressed: () {
            if (required && ctl.text.trim().isEmpty) return;
            Navigator.pop(c, ctl.text.trim());
          },
          child: const Text('إرسال'),
        ),
      ],
    ),
  );
  return r;
}

Future<void> openLink(BuildContext context, String url) async {
  final ok = await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication).catchError((_) => false);
  if (!ok && context.mounted) toast(context, 'ما قدرنا نفتح الرابط.');
}

Future<void> call(BuildContext context, String phone) => openLink(context, 'tel:$phone');

/// Runs [action], shows its error, and returns its result (null on error).
Future<T?> busy<T>(BuildContext context, Future<T> Function() action, {String? done}) async {
  try {
    final r = await action();
    if (done != null && context.mounted) toast(context, done);
    return r;
  } catch (e) {
    if (context.mounted) toastError(context, e);
    return null;
  }
}

class EmptyState extends StatelessWidget {
  const EmptyState({super.key, required this.icon, required this.title, this.body, this.action, this.onAction});

  final IconData icon;
  final String title;
  final String? body;
  final String? action;
  final VoidCallback? onAction;

  @override
  Widget build(BuildContext context) => Center(
    child: Padding(
      padding: const EdgeInsets.all(32),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(
            width: 84,
            height: 84,
            decoration: const BoxDecoration(color: BrandColors.mint, shape: BoxShape.circle),
            child: Icon(icon, size: 40, color: BrandColors.primary),
          ),
          const SizedBox(height: 16),
          Text(title, textAlign: TextAlign.center, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800)),
          if (body != null) ...[
            const SizedBox(height: 6),
            Text(body!, textAlign: TextAlign.center, style: const TextStyle(color: BrandColors.textMuted)),
          ],
          if (action != null) ...[
            const SizedBox(height: 16),
            FilledButton(style: FilledButton.styleFrom(minimumSize: const Size(180, 48)), onPressed: onAction, child: Text(action!)),
          ],
        ],
      ),
    ),
  );
}

class ErrorRetry extends StatelessWidget {
  const ErrorRetry({super.key, required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => EmptyState(
    icon: Icons.wifi_off_rounded,
    title: error is ApiError ? (error as ApiError).message : 'ما قدرنا نجيب البيانات.',
    action: 'جرّب كمان مرة',
    onAction: onRetry,
  );
}

/// Loads [load] and builds [builder]; pull to refresh; error with retry.
class Loader<T> extends StatefulWidget {
  const Loader({super.key, required this.load, required this.builder});

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, Future<void> Function() reload) builder;

  @override
  State<Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<Loader<T>> {
  T? _data;
  Object? _error;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _reload();
  }

  Future<void> _reload() async {
    setState(() => _loading = _data == null);
    try {
      final d = await widget.load();
      if (mounted) setState(() { _data = d; _error = null; _loading = false; });
    } catch (e) {
      if (mounted) setState(() { _error = e; _loading = false; });
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_data == null) return ErrorRetry(error: _error ?? 'x', onRetry: _reload);
    return RefreshIndicator(onRefresh: _reload, child: widget.builder(context, _data as T, _reload));
  }
}

/// An endless list of a paginated API endpoint.
class PagedList extends StatefulWidget {
  const PagedList({super.key, required this.path, this.query, required this.itemBuilder, required this.empty, this.header, this.padding});

  final String path;
  final Map<String, dynamic>? query;
  final Widget Function(BuildContext context, Map<String, dynamic> item, VoidCallback reload) itemBuilder;
  final Widget empty;
  final Widget? header;
  final EdgeInsets? padding;

  @override
  State<PagedList> createState() => PagedListState();
}

class PagedListState extends State<PagedList> {
  final _items = <Map<String, dynamic>>[];
  int _page = 0;
  bool _more = true, _loading = false;
  Object? _error;

  @override
  void initState() {
    super.initState();
    reload();
  }

  @override
  void didUpdateWidget(PagedList oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.path != widget.path || "${oldWidget.query}" != "${widget.query}") reload();
  }

  Future<void> reload() async {
    _items.clear();
    _page = 0;
    _more = true;
    _error = null;
    await _next();
  }

  Future<void> _next() async {
    if (_loading || !_more) return;
    setState(() => _loading = true);
    try {
      final p = await SessionScope.read(context).api.page(widget.path, page: _page + 1, query: widget.query);
      _page++;
      _items.addAll(p.items);
      _more = p.hasMore;
      _error = null;
    } catch (e) {
      _error = e;
    }
    if (mounted) setState(() => _loading = false);
  }

  @override
  Widget build(BuildContext context) {
    if (_items.isEmpty && _loading) return const Center(child: CircularProgressIndicator());
    if (_items.isEmpty && _error != null) return ErrorRetry(error: _error!, onRetry: reload);
    final header = widget.header;
    return RefreshIndicator(
      onRefresh: reload,
      child: NotificationListener<ScrollNotification>(
        onNotification: (n) {
          if (n.metrics.pixels > n.metrics.maxScrollExtent - 300) _next();
          return false;
        },
        child: ListView.separated(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: widget.padding ?? const EdgeInsets.fromLTRB(16, 8, 16, 96),
          itemCount: _items.isEmpty ? (header == null ? 1 : 2) : _items.length + (header == null ? 0 : 1) + (_more ? 1 : 0),
          separatorBuilder: (_, _) => const SizedBox(height: 10),
          itemBuilder: (c, i) {
            if (header != null) {
              if (i == 0) return header;
              i--;
            }
            if (_items.isEmpty) return SizedBox(height: 420, child: widget.empty);
            if (i >= _items.length) {
              return const Padding(padding: EdgeInsets.all(16), child: Center(child: CircularProgressIndicator()));
            }
            return widget.itemBuilder(c, _items[i], reload);
          },
        ),
      ),
    );
  }
}

class Pill extends StatelessWidget {
  const Pill(this.text, {super.key, this.color = BrandColors.forest, this.background = BrandColors.mint, this.icon});

  final String text;
  final Color color;
  final Color background;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
    decoration: BoxDecoration(color: background, borderRadius: BorderRadius.circular(20)),
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (icon != null) ...[Icon(icon, size: 14, color: color), const SizedBox(width: 4)],
        Text(text, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w700)),
      ],
    ),
  );
}

/// Colour of a status pill: good / waiting / bad / neutral.
Pill statusPill(String status, String label) {
  const good = {'open', 'hired', 'offered', 'accepted', 'done', 'released', 'completed', 'funded', 'paid'};
  const bad = {'rejected', 'cancelled', 'withdrawn', 'refunded', 'closed', 'disputed'};
  const wait = {'new', 'pending', 'reviewing', 'awaiting_payment', 'submitted', 'assigned', 'owed', 'draft'};
  if (good.contains(status)) return Pill(label, color: BrandColors.incoming, background: BrandColors.incomingBg);
  if (bad.contains(status)) return Pill(label, color: BrandColors.danger, background: BrandColors.dangerBg);
  if (wait.contains(status)) return Pill(label, color: BrandColors.warning, background: BrandColors.warningBg);
  return Pill(label, color: BrandColors.jobs, background: BrandColors.jobsBg);
}

class Avatar extends StatelessWidget {
  const Avatar({super.key, this.url, required this.name, this.size = 48});

  final String? url;
  final String name;
  final double size;

  @override
  Widget build(BuildContext context) {
    final initial = name.trim().isEmpty ? '؟' : name.trim()[0];
    return CircleAvatar(
      radius: size / 2,
      backgroundColor: BrandColors.jobsBg,
      foregroundImage: url == null ? null : NetworkImage(url!),
      child: Text(initial, style: TextStyle(color: BrandColors.jobs, fontWeight: FontWeight.w800, fontSize: size * .4)),
    );
  }
}

/// A white rounded card with padding.
class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.onTap, this.padding = const EdgeInsets.all(16)});

  final Widget child;
  final VoidCallback? onTap;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) => Card(
    clipBehavior: Clip.antiAlias,
    child: InkWell(onTap: onTap, child: Padding(padding: padding, child: child)),
  );
}

/// A label · value row inside a panel.
class InfoRow extends StatelessWidget {
  const InfoRow(this.icon, this.text, {super.key});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 3),
    child: Row(
      children: [
        Icon(icon, size: 17, color: BrandColors.textMuted),
        const SizedBox(width: 8),
        Expanded(child: Text(text, style: const TextStyle(color: BrandColors.textMuted, fontSize: 13.5))),
      ],
    ),
  );
}

/// Pick one item from a list in a searchable bottom sheet.
Future<Map<String, dynamic>?> pickFrom(BuildContext context, String title, List<Map<String, dynamic>> items,
    {String Function(Map<String, dynamic>)? label, String Function(Map<String, dynamic>)? sub}) {
  return showModalBottomSheet<Map<String, dynamic>>(
    context: context,
    isScrollControlled: true,
    builder: (c) => _PickSheet(title: title, items: items, label: label ?? (m) => '${m['name']}', sub: sub),
  );
}

class _PickSheet extends StatefulWidget {
  const _PickSheet({required this.title, required this.items, required this.label, this.sub});

  final String title;
  final List<Map<String, dynamic>> items;
  final String Function(Map<String, dynamic>) label;
  final String Function(Map<String, dynamic>)? sub;

  @override
  State<_PickSheet> createState() => _PickSheetState();
}

class _PickSheetState extends State<_PickSheet> {
  String q = '';

  @override
  Widget build(BuildContext context) {
    final items = widget.items
        .where((m) => q.isEmpty || widget.label(m).contains(q) || (widget.sub?.call(m).contains(q) ?? false))
        .toList();
    return SizedBox(
      height: MediaQuery.of(context).size.height * .75,
      child: Column(
        children: [
          Text(widget.title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800)),
          Padding(
            padding: const EdgeInsets.all(16),
            child: TextField(
              decoration: const InputDecoration(hintText: 'ابحث…', prefixIcon: Icon(Icons.search_rounded)),
              onChanged: (v) => setState(() => q = v.trim()),
            ),
          ),
          Expanded(
            child: ListView.builder(
              itemCount: items.length,
              itemBuilder: (c, i) => ListTile(
                title: Text(widget.label(items[i])),
                subtitle: widget.sub == null ? null : Text(widget.sub!(items[i])),
                onTap: () => Navigator.pop(context, items[i]),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// A tappable field that opens a picker.
class PickerField extends StatelessWidget {
  const PickerField({super.key, required this.label, required this.value, required this.onTap, this.icon, this.error});

  final String label;
  final String? value;
  final VoidCallback onTap;
  final IconData? icon;
  final String? error;

  @override
  Widget build(BuildContext context) => InkWell(
    onTap: onTap,
    borderRadius: BorderRadius.circular(12),
    child: InputDecorator(
      decoration: InputDecoration(
        labelText: label,
        prefixIcon: icon == null ? null : Icon(icon),
        suffixIcon: const Icon(Icons.expand_more_rounded),
        errorText: error,
      ),
      child: Text(value ?? 'اختار', style: TextStyle(color: value == null ? BrandColors.textMuted : BrandColors.text)),
    ),
  );
}

/// Chips with an add field, for skills.
class TagsField extends StatefulWidget {
  const TagsField({super.key, required this.tags, required this.onChanged, this.label = 'المهارات', this.max = 20});

  final List<String> tags;
  final ValueChanged<List<String>> onChanged;
  final String label;
  final int max;

  @override
  State<TagsField> createState() => _TagsFieldState();
}

class _TagsFieldState extends State<TagsField> {
  final _ctl = TextEditingController();
  List<String> _suggestions = [];

  Future<void> _suggest(String q) async {
    if (q.trim().length < 2) {
      setState(() => _suggestions = []);
      return;
    }
    try {
      final r = await SessionScope.read(context).api.get('skills', {'q': q.trim()}) as List;
      if (mounted) {
        setState(() => _suggestions = r.map((e) => '${e['name']}').where((s) => !widget.tags.contains(s)).take(6).toList());
      }
    } catch (_) {}
  }

  void _add(String s) {
    s = s.trim();
    if (s.isEmpty || widget.tags.contains(s) || widget.tags.length >= widget.max) return;
    widget.onChanged([...widget.tags, s]);
    _ctl.clear();
    setState(() => _suggestions = []);
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      TextField(
        controller: _ctl,
        decoration: InputDecoration(
          labelText: widget.label,
          hintText: 'اكتب مهارة واضغط +',
          suffixIcon: IconButton(icon: const Icon(Icons.add_circle_rounded), onPressed: () => _add(_ctl.text)),
        ),
        onChanged: _suggest,
        onSubmitted: _add,
      ),
      if (_suggestions.isNotEmpty)
        Wrap(spacing: 6, children: [for (final s in _suggestions) ActionChip(label: Text(s), onPressed: () => _add(s))]),
      const SizedBox(height: 6),
      Wrap(
        spacing: 6,
        runSpacing: 6,
        children: [
          for (final t in widget.tags)
            InputChip(label: Text(t), onDeleted: () => widget.onChanged(widget.tags.where((x) => x != t).toList())),
        ],
      ),
    ],
  );
}

/// Stars (1–5) and an optional comment, or null if cancelled.
Future<(int, String)?> askRating(BuildContext context, String title) async {
  var rating = 5;
  final comment = TextEditingController();
  final ok = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    builder: (c) => StatefulBuilder(
      builder: (c, set) => Padding(
        padding: EdgeInsets.fromLTRB(20, 0, 20, MediaQuery.of(c).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          Text(title, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w800), textAlign: TextAlign.center),
          Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            for (var i = 1; i <= 5; i++)
              IconButton(
                iconSize: 36,
                icon: Icon(i <= rating ? Icons.star_rounded : Icons.star_border_rounded, color: const Color(0xFFF2A900)),
                onPressed: () => set(() => rating = i),
              ),
          ]),
          TextField(controller: comment, maxLines: 2, decoration: const InputDecoration(labelText: 'تعليق (اختياري)')),
          const SizedBox(height: 14),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: const Text('إرسال')),
        ]),
      ),
    ),
  );
  return ok == true ? (rating, comment.text.trim()) : null;
}
