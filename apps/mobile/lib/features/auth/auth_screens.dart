import 'package:flutter/material.dart';

import '../../core/api.dart';
import '../../core/config.dart';
import '../../core/session.dart';
import '../../core/theme.dart';
import '../../widgets/brand.dart';

/// Sign in or create an account (one screen, two modes).
class WelcomeScreen extends StatefulWidget {
  const WelcomeScreen({super.key});

  @override
  State<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends State<WelcomeScreen> {
  bool _register = false, _busy = false, _hide = true;
  final _name = TextEditingController(), _phone = TextEditingController(), _password = TextEditingController();
  ApiError? _error;

  Future<void> _submit() async {
    setState(() { _busy = true; _error = null; });
    final s = SessionScope.read(context);
    try {
      if (_register) {
        await s.register(_name.text.trim(), _phone.text.trim(), _password.text);
      } else {
        await s.signIn(_phone.text.trim(), _password.text);
      }
    } on ApiError catch (e) {
      setState(() => _error = e);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          BrandHero(
            padding: const EdgeInsets.fromLTRB(22, 26, 22, 26),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Row(
                  children: [
                    BrandMark(size: 44, white: true),
                    SizedBox(width: 10),
                    Text('ترياق جوب', style: TextStyle(color: Colors.white, fontSize: 24, fontWeight: FontWeight.w800)),
                  ],
                ),
                const SizedBox(height: 14),
                const Text('شغلك الجاي بسوريا، بمكان واحد', style: TextStyle(color: Colors.white, fontSize: 17, fontWeight: FontWeight.w700)),
                const SizedBox(height: 6),
                Text('وظائف، حرفيين قريبين منك، ومشاريع فريلانس مع دفع مضمون.',
                    style: TextStyle(color: Colors.white.withValues(alpha: .85))),
                const SizedBox(height: 14),
                const Wrap(spacing: 8, runSpacing: 8, children: [
                  _HeroChip(Icons.work_rounded, 'وظائف'),
                  _HeroChip(Icons.handyman_rounded, 'حرفيين'),
                  _HeroChip(Icons.laptop_mac_rounded, 'فريلانس'),
                ]),
              ],
            ),
          ),
          const SizedBox(height: 24),
          SegmentedButton<bool>(
            segments: const [
              ButtonSegment(value: false, label: Text('دخول')),
              ButtonSegment(value: true, label: Text('حساب جديد')),
            ],
            selected: {_register},
            onSelectionChanged: (v) => setState(() { _register = v.first; _error = null; }),
          ),
          const SizedBox(height: 18),
          if (_register) ...[
            TextField(
              controller: _name,
              textInputAction: TextInputAction.next,
              decoration: InputDecoration(labelText: 'اسمك', prefixIcon: const Icon(Icons.person_rounded), errorText: _error?.field('name')),
            ),
            const SizedBox(height: 12),
          ],
          TextField(
            controller: _phone,
            keyboardType: TextInputType.phone,
            textInputAction: TextInputAction.next,
            textDirection: TextDirection.ltr,
            decoration: InputDecoration(
              labelText: 'رقم الموبايل',
              hintText: '09xxxxxxxx',
              prefixIcon: const Icon(Icons.phone_iphone_rounded),
              errorText: _error?.field('phone'),
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _password,
            obscureText: _hide,
            onSubmitted: (_) => _submit(),
            decoration: InputDecoration(
              labelText: 'كلمة السر',
              helperText: _register ? '8 أحرف عالأقل، مو كلها أرقام' : null,
              prefixIcon: const Icon(Icons.lock_rounded),
              suffixIcon: IconButton(
                icon: Icon(_hide ? Icons.visibility_rounded : Icons.visibility_off_rounded),
                onPressed: () => setState(() => _hide = !_hide),
              ),
              errorText: _error?.field('password'),
            ),
          ),
          if (_error != null && _error!.fields.isEmpty) ...[
            const SizedBox(height: 12),
            Text(_error!.message, style: const TextStyle(color: BrandColors.danger, fontWeight: FontWeight.w600)),
          ],
          const SizedBox(height: 20),
          FilledButton(
            onPressed: _busy ? null : _submit,
            child: _busy
                ? const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2.5, color: Colors.white))
                : Text(_register ? 'إنشاء الحساب' : 'دخول'),
          ),
          if (demoBuild && !_register) ...[
            const SizedBox(height: 20),
            Container(
              padding: const EdgeInsets.all(14),
              decoration: BoxDecoration(color: BrandColors.warningBg, borderRadius: BorderRadius.circular(14)),
              child: const Text(
                'نسخة تجريبية: كل البيانات وهمية.\n'
                'جرّب 0999000002 (باحث عن شغل) أو 0999000004 (سبّاك) أو 0999000007 (صاحب شركة)، '
                'وكلمة السر Demo12345.',
                style: TextStyle(color: BrandColors.warning, fontWeight: FontWeight.w600, height: 1.6),
              ),
            ),
          ],
        ],
      ),
    ),
  );
}

class _HeroChip extends StatelessWidget {
  const _HeroChip(this.icon, this.text);

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
    decoration: BoxDecoration(color: Colors.white.withValues(alpha: .16), borderRadius: BorderRadius.circular(20)),
    child: Row(mainAxisSize: MainAxisSize.min, children: [
      Icon(icon, color: Colors.white, size: 16),
      const SizedBox(width: 6),
      Text(text, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
    ]),
  );
}
