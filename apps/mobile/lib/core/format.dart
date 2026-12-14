/// Numbers and dates the Syrian way: 1,500,000 ل.س, "منذ 3 أيام".
String money(num? amount, [String currency = 'SYP']) {
  if (amount == null) return '';
  final s = amount.round().toString();
  final b = StringBuffer();
  for (var i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) b.write(',');
    b.write(s[i]);
  }
  return currency == 'USD' ? '\$$b' : '$b ل.س';
}

String salaryRange(num? lo, num? hi, String currency) {
  if (lo == null && hi == null) return 'الراتب حسب المقابلة';
  if (lo != null && hi != null) return '${money(lo, currency)} – ${money(hi, currency)}';
  return lo != null ? 'من ${money(lo, currency)}' : 'لحد ${money(hi, currency)}';
}

DateTime? parseDate(dynamic v) => v == null ? null : DateTime.tryParse('$v')?.toLocal();

String ago(dynamic iso) {
  final d = parseDate(iso);
  if (d == null) return '';
  final diff = DateTime.now().difference(d);
  if (diff.inMinutes < 1) return 'هلق';
  if (diff.inMinutes < 60) return 'منذ ${diff.inMinutes} دقيقة';
  if (diff.inHours < 24) return 'منذ ${diff.inHours} ساعة';
  if (diff.inDays == 1) return 'مبارح';
  if (diff.inDays < 30) return 'منذ ${diff.inDays} يوم';
  return dateOnly(iso);
}

String dateOnly(dynamic iso) {
  final d = parseDate(iso);
  if (d == null) return '';
  return '${d.year}/${d.month}/${d.day}';
}

String dateTime(dynamic iso) {
  final d = parseDate(iso);
  if (d == null) return '';
  final h = d.hour.toString().padLeft(2, '0');
  final m = d.minute.toString().padLeft(2, '0');
  return '${dateOnly(iso)} · $h:$m';
}

String stars(num? rating) => rating == null ? 'جديد' : '★ ${rating.toStringAsFixed(1)}';
