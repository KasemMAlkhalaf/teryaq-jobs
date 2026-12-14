"""Reference data loaded by migration 0002 and `manage.py load_catalog`.
Slugs are stable keys: rename the Arabic freely, never change a slug."""

# slug, name, (lat, lng) of the governorate centre, [cities]
GOVERNORATES = [
    ('damascus', 'دمشق', (33.5138, 36.2765), ['دمشق']),
    ('rif-dimashq', 'ريف دمشق', (33.5711, 36.4019),
     ['دوما', 'جرمانا', 'صحنايا', 'قدسيا', 'التل', 'داريا', 'قطنا', 'الكسوة', 'الزبداني', 'النبك', 'يبرود']),
    ('aleppo', 'حلب', (36.2021, 37.1343), ['حلب', 'منبج', 'الباب', 'عفرين', 'أعزاز', 'السفيرة']),
    ('homs', 'حمص', (34.7324, 36.7137), ['حمص', 'تدمر', 'القصير', 'الرستن', 'تلكلخ']),
    ('hama', 'حماة', (35.1318, 36.7578), ['حماة', 'سلمية', 'مصياف', 'محردة', 'السقيلبية']),
    ('latakia', 'اللاذقية', (35.5317, 35.7900), ['اللاذقية', 'جبلة', 'القرداحة', 'الحفة']),
    ('tartus', 'طرطوس', (34.8890, 35.8866), ['طرطوس', 'بانياس', 'صافيتا', 'الدريكيش', 'الشيخ بدر']),
    ('idlib', 'إدلب', (35.9306, 36.6339), ['إدلب', 'معرة النعمان', 'أريحا', 'جسر الشغور', 'سراقب']),
    ('daraa', 'درعا', (32.6189, 36.1021), ['درعا', 'إزرع', 'الصنمين', 'نوى', 'بصرى الشام']),
    ('suwayda', 'السويداء', (32.7090, 36.5695), ['السويداء', 'شهبا', 'صلخد']),
    ('quneitra', 'القنيطرة', (33.1257, 35.8249), ['القنيطرة', 'خان أرنبة']),
    ('deir-ez-zor', 'دير الزور', (35.3359, 40.1408), ['دير الزور', 'الميادين', 'البوكمال']),
    ('raqqa', 'الرقة', (35.9528, 39.0079), ['الرقة', 'الطبقة', 'تل أبيض']),
    ('hasakah', 'الحسكة', (36.5024, 40.7477), ['الحسكة', 'القامشلي', 'رأس العين', 'المالكية']),
]

# kind -> [(slug, name, Material icon name)]
CATEGORIES = {
    'job': [
        ('accounting', 'محاسبة ومالية', 'calculate'),
        ('sales', 'مبيعات', 'storefront'),
        ('marketing', 'تسويق', 'campaign'),
        ('it', 'تقنية معلومات وبرمجة', 'computer'),
        ('engineering', 'هندسة', 'engineering'),
        ('teaching', 'تعليم وتدريب', 'school'),
        ('medical', 'طب وتمريض', 'medical_services'),
        ('pharmacy', 'صيدلة', 'medication'),
        ('admin', 'إدارة وسكرتاريا', 'business_center'),
        ('customer-service', 'خدمة عملاء', 'support_agent'),
        ('hospitality', 'مطاعم وفنادق', 'restaurant'),
        ('driving', 'قيادة وتوصيل', 'local_shipping'),
        ('media', 'تصميم وإعلام', 'palette'),
        ('legal', 'قانون', 'gavel'),
        ('hr', 'موارد بشرية', 'groups'),
        ('industry', 'صناعة وإنتاج', 'factory'),
        ('job-other', 'وظائف أخرى', 'work'),
    ],
    'trade': [
        ('plumbing', 'سباكة', 'plumbing'),
        ('electrical', 'كهرباء', 'electrical_services'),
        ('painting', 'دهان', 'format_paint'),
        ('carpentry', 'نجارة', 'carpenter'),
        ('aluminium', 'حدادة وألمنيوم', 'hardware'),
        ('hvac', 'تكييف وتبريد', 'ac_unit'),
        ('tiling', 'بلاط وسيراميك', 'grid_on'),
        ('solar', 'طاقة شمسية', 'solar_power'),
        ('appliances', 'صيانة أجهزة منزلية', 'kitchen'),
        ('cleaning', 'تنظيف', 'cleaning_services'),
        ('moving', 'نقل عفش', 'local_shipping'),
        ('gardening', 'حدائق', 'yard'),
        ('construction', 'بناء وترميم', 'construction'),
        ('car-repair', 'صيانة سيارات', 'car_repair'),
        ('tailoring', 'خياطة', 'checkroom'),
        ('trade-other', 'حرف أخرى', 'handyman'),
    ],
    'freelance': [
        ('graphic-design', 'تصميم جرافيك', 'brush'),
        ('web-dev', 'برمجة مواقع', 'code'),
        ('mobile-dev', 'تطبيقات موبايل', 'phone_android'),
        ('writing', 'كتابة ومحتوى', 'edit_note'),
        ('translation', 'ترجمة', 'translate'),
        ('digital-marketing', 'تسويق إلكتروني', 'trending_up'),
        ('video', 'مونتاج فيديو', 'movie'),
        ('photography', 'تصوير', 'photo_camera'),
        ('architecture', 'هندسة معمارية وديكور', 'architecture'),
        ('consulting', 'استشارات', 'lightbulb'),
        ('data-entry', 'إدخال بيانات', 'keyboard'),
        ('tutoring', 'تدريس عن بعد', 'cast_for_education'),
        ('freelance-other', 'خدمات أخرى', 'more_horiz'),
    ],
}

# A starter list; people can add their own skills from their profile.
SKILLS = [
    'Microsoft Excel', 'Microsoft Word', 'محاسبة', 'برنامج الأمين', 'إدارة مخزون', 'مبيعات ميدانية',
    'خدمة عملاء', 'اللغة الإنكليزية', 'اللغة التركية', 'اللغة الألمانية', 'قيادة سيارة', 'رخصة عمومي',
    'Python', 'Django', 'Laravel', 'PHP', 'JavaScript', 'React', 'Flutter', 'SQL', 'شبكات',
    'صيانة حواسيب', 'Photoshop', 'Illustrator', 'Premiere', 'AutoCAD', 'Revit', '3ds Max',
    'تسويق عبر وسائل التواصل', 'كتابة محتوى', 'ترجمة عربي-إنكليزي', 'تدريس', 'تمريض', 'إسعافات أولية',
    'طبخ', 'باريستا', 'سباكة', 'تمديدات كهربائية', 'تركيب طاقة شمسية', 'دهان ديكور', 'نجارة موبيليا',
    'تكييف وتبريد', 'لحام',
]
