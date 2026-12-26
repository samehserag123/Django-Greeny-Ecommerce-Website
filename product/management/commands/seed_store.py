"""Fill the store with a small Arabic/English catalogue that matches the photos in media/catalog.

Safe to run again: rows are matched by slug, and nothing is deleted. The random products and
brands that dummy_data.py creates are only hidden (is_active=False).
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from product.models import Brand, Category, Product, ProductImages
from settings.models import Company, DeliveryFee

CATEGORIES = [
    ('phones', 'Phones', 'موبايلات', 'catalog/iphone-14-pro-gold.webp'),
    ('laptops', 'Laptops', 'لابتوبات', 'catalog/macbook-pro-13.webp'),
    ('watches', 'Smart watches', 'ساعات ذكية', 'catalog/apple-watch-series-8.webp'),
]

BRANDS = [
    ('Apple', 'أبل', 'apple-mark.png'), ('Samsung', 'سامسونج', 'Samsung.png'),
    ('Huawei', 'هواوي', 'Huawei.png'), ('Xiaomi', 'شاومي', 'Redmi.png'),
    ('Oppo', 'أوبو', 'oppo.png'), ('Realme', 'ريلمي', 'Realme.png'), ('Nokia', 'نوكيا', 'Nokia.png'),
]

# slug, category, price, old price, flag, extra photos, (name, subtitle, description) in English then Arabic.
# The photo is catalog/<slug>.webp. Later rows appear first in the store.
PRODUCTS = [
    ('iphone-12-purple', 'phones', 599, 699, 'Sale', [],
     ('iPhone 12 - Purple', '6.1-inch OLED display, A14 Bionic chip and 5G.',
      'A light phone with a flat aluminium frame and a bright OLED screen.\n\n'
      'The dual 12 MP camera shoots wide and ultra-wide photos, and Night mode keeps detail in low light.'),
     ('آيفون 12 - بنفسجي', 'شاشة OLED مقاس 6.1 بوصة، ومعالج A14 Bionic، ويدعم 5G.',
      'موبايل خفيف بإطار ألومنيوم مسطح وشاشة OLED ساطعة.\n\n'
      'كاميرا مزدوجة بدقة 12 ميجابكسل للصور العريضة والعريضة جدًا، والوضع الليلي يحافظ على التفاصيل في الإضاءة الضعيفة.')),
    ('apple-watch-series-6', 'watches', 299, 399, 'Sale', [],
     ('Apple Watch Series 6', 'Blood oxygen sensor, ECG app and an always-on display.',
      'Track your workouts, heart rate and sleep from your wrist.\n\n'
      'The always-on screen shows the time without lifting your arm, and the watch is water resistant to 50 metres.'),
     ('ساعة أبل Series 6', 'مستشعر أكسجين الدم، وتطبيق تخطيط القلب، وشاشة تعمل دائمًا.',
      'تابع تمارينك ونبضك ونومك من على معصمك.\n\n'
      'الشاشة تعرض الوقت دون رفع ذراعك، والساعة مقاومة للماء حتى عمق 50 مترًا.')),
    ('macbook-air-13', 'laptops', 899, 999, 'Sale', [],
     ('MacBook Air 13-inch', 'The thin, light laptop for study and everyday work.',
      'A slim aluminium body that fits in any bag, with a comfortable keyboard and a large trackpad.\n\n'
      'A good choice for browsing, writing, meetings and video.'),
     ('ماك بوك إير 13 بوصة', 'لابتوب نحيف وخفيف للدراسة والعمل اليومي.',
      'هيكل ألومنيوم نحيف يناسب أي حقيبة، مع لوحة مفاتيح مريحة ولوحة لمس كبيرة.\n\n'
      'اختيار جيد للتصفح والكتابة والاجتماعات ومشاهدة الفيديو.')),
    ('apple-watch-nike', 'watches', 399, None, 'Feature', [],
     ('Apple Watch Nike - Midnight', 'Breathable sport band and Nike watch faces.',
      'Made for runners: the perforated band lets your skin breathe, and Nike Run Club is one tap away.\n\n'
      'Midnight aluminium case.'),
     ('ساعة أبل Nike - ميدنايت', 'سوار رياضي يسمح بمرور الهواء، وواجهات Nike.',
      'مصممة للعدّائين: السوار المثقّب يريح البشرة، وتطبيق Nike Run Club على بعد لمسة.\n\n'
      'هيكل ألومنيوم بلون ميدنايت.')),
    ('iphone-14-starlight', 'phones', 799, None, 'New', [],
     ('iPhone 14 - Starlight', '6.1-inch display, better low-light photos and Crash Detection.',
      'The main camera takes in more light for sharper photos in the evening, and Action mode steadies video while you move.\n\n'
      'A15 Bionic chip and all-day battery life.'),
     ('آيفون 14 - ستارلايت', 'شاشة 6.1 بوصة، وصور أفضل في الإضاءة الضعيفة، واكتشاف الحوادث.',
      'الكاميرا الرئيسية تلتقط ضوءًا أكثر لصور أوضح في المساء، ووضع الحركة يثبّت الفيديو أثناء المشي.\n\n'
      'معالج A15 Bionic وبطارية تدوم طوال اليوم.')),
    ('macbook-pro-13', 'laptops', 1299, None, 'Feature', ['catalog/macbook-glow.webp'],
     ('MacBook Pro 13-inch M2', 'M2 chip, Touch Bar and long battery life.',
      'The M2 chip handles photo editing, code and 4K video, and the Retina display shows accurate colour.\n\n'
      'The Touch Bar puts shortcuts above the keyboard.'),
     ('ماك بوك برو 13 بوصة M2', 'معالج M2، وشريط اللمس Touch Bar، وبطارية طويلة العمر.',
      'معالج M2 مناسب لتحرير الصور والبرمجة وفيديو 4K، وشاشة Retina تعرض ألوانًا دقيقة.\n\n'
      'شريط Touch Bar يضع الاختصارات فوق لوحة المفاتيح.')),
    ('apple-watch-series-8', 'watches', 399, None, 'New', ['products/12.jpg'],
     ('Apple Watch Series 8 - Starlight', 'Temperature sensing, ECG and Crash Detection.',
      'More health insight than before, with a temperature sensor and detailed sleep stages.\n\n'
      'Starlight aluminium case with a matching sport band.'),
     ('ساعة أبل Series 8 - ستارلايت', 'استشعار الحرارة، وتخطيط القلب، واكتشاف الحوادث.',
      'معلومات صحية أكثر من قبل، مع مستشعر للحرارة وتفاصيل لمراحل النوم.\n\n'
      'هيكل ألومنيوم بلون ستارلايت مع سوار رياضي من نفس اللون.')),
    ('iphone-14-blue', 'phones', 799, None, 'Feature', ['products/5.jpg'],
     ('iPhone 14 - Blue', 'A15 Bionic chip and an advanced dual camera.',
      'A soft blue finish, a tough Ceramic Shield front and a dual camera for photos and Cinematic video.\n\n'
      'A15 Bionic chip with 5G.'),
     ('آيفون 14 - أزرق', 'معالج A15 Bionic وكاميرا مزدوجة متطورة.',
      'لون أزرق هادئ، وواجهة Ceramic Shield متينة، وكاميرا مزدوجة للصور والفيديو السينمائي.\n\n'
      'معالج A15 Bionic ويدعم 5G.')),
    ('macbook-pro-14', 'laptops', 1999, None, 'New', [],
     ('MacBook Pro 14-inch', 'Liquid Retina XDR display for creative work.',
      'A brighter, smoother display with refresh rates up to 120 Hz, made for editing, design and development.\n\n'
      'HDMI, SD card slot and MagSafe charging are built in.'),
     ('ماك بوك برو 14 بوصة', 'شاشة Liquid Retina XDR للأعمال الإبداعية.',
      'شاشة أكثر سطوعًا وسلاسة بتردد يصل إلى 120 هرتز، للمونتاج والتصميم والبرمجة.\n\n'
      'منافذ HDMI وبطاقة SD وشحن MagSafe مدمجة.')),
    ('apple-watch-ultra', 'watches', 799, None, 'Feature', [],
     ('Apple Watch Ultra', 'Titanium case for adventure and endurance sport.',
      'A 49 mm titanium case, a bright display and a programmable Action button.\n\n'
      'The orange Alpine Loop stays fixed while you climb, run or hike.'),
     ('ساعة أبل ألترا', 'هيكل من التيتانيوم للمغامرات ورياضات التحمّل.',
      'هيكل تيتانيوم مقاس 49 ملم، وشاشة ساطعة، وزر إجراء قابل للتخصيص.\n\n'
      'سوار Alpine البرتقالي يظل ثابتًا أثناء التسلق والجري والمشي الطويل.')),
    ('iphone-14-pro-gold', 'phones', 949, 999, 'Sale', [],
     ('iPhone 14 Pro - Gold', 'Dynamic Island, 48 MP camera and an always-on display.',
      'The 6.1-inch display keeps the time and widgets in view, and Dynamic Island shows calls and music at a glance.\n\n'
      'A16 Bionic chip and a 48 MP main camera.'),
     ('آيفون 14 برو - ذهبي', 'Dynamic Island، وكاميرا 48 ميجابكسل، وشاشة تعمل دائمًا.',
      'شاشة 6.1 بوصة تُبقي الوقت والأدوات ظاهرة، وDynamic Island تعرض المكالمات والموسيقى بنظرة واحدة.\n\n'
      'معالج A16 Bionic وكاميرا رئيسية 48 ميجابكسل.')),
    ('iphone-14-pro-max-black', 'phones', 1099, None, 'New', [],
     ('iPhone 14 Pro Max - Space Black', 'The largest display and the longest battery life in the range.',
      'A 6.7-inch display with Dynamic Island in a stainless steel frame.\n\n'
      'A16 Bionic chip, a 48 MP main camera and a 3x telephoto lens.'),
     ('آيفون 14 برو ماكس - أسود فلكي', 'أكبر شاشة وأطول عمر بطارية في السلسلة.',
      'شاشة 6.7 بوصة مع Dynamic Island داخل إطار من الستانلس ستيل.\n\n'
      'معالج A16 Bionic، وكاميرا رئيسية 48 ميجابكسل، وعدسة تقريب 3x.')),
]


class Command(BaseCommand):
    help = 'Add the Arabic/English sample catalogue and hide the randomly generated one.'

    def add_arguments(self, parser):
        parser.add_argument('--keep-dummy', action='store_true', help='leave the random products and brands visible')

    @transaction.atomic
    def handle(self, *args, **options):
        categories = {}
        for order, (slug, name, name_ar, image) in enumerate(CATEGORIES):
            categories[slug], _ = Category.objects.get_or_create(
                slug=slug, defaults={'name': name, 'name_ar': name_ar, 'image': image, 'order': order})

        brands = {}
        for name, name_ar, image in BRANDS:
            brand = Brand.objects.filter(name__iexact=name).first() or Brand(name=name)
            brand.name, brand.name_ar, brand.image, brand.is_active = name, name_ar, f'brand/{image}', True
            brand.save()
            brands[name] = brand

        for index, (slug, category, price, old_price, flag, photos, en, ar) in enumerate(PRODUCTS):
            product, created = Product.objects.get_or_create(slug=slug, defaults={
                'name': en[0], 'subtitle': en[1], 'description': en[2],
                'name_ar': ar[0], 'subtitle_ar': ar[1], 'description_ar': ar[2],
                'image': f'catalog/{slug}.webp', 'price': price, 'old_price': old_price, 'flag': flag,
                'sku': 700100 + index, 'category': categories[category], 'brand': brands['Apple'],
            })
            if created:
                ProductImages.objects.bulk_create([ProductImages(Product=product, image=photo) for photo in photos])

        # The one real product in the bundled database gets its Arabic text and a sharper photo.
        Product.objects.filter(slug='apple-macbook', name_ar='', image='products/mac.jpg').update(
            name='Apple MacBook', name_ar='أبل ماك بوك',
            subtitle='Apple MacBook Pro 2023', subtitle_ar='أبل ماك بوك برو 2023',
            description='The best of Apple in one laptop.', description_ar='أفضل ما في أبل في لابتوب واحد.',
            image='catalog/macbook-glow.webp', category=categories['laptops'], brand=brands['Apple'])

        if not Company.objects.exclude(name='Amazon').exists():
            sample = Company.objects.last()
            Company.objects.create(
                name='Greeny', name_ar='جريني',
                about='Phones, laptops and smart watches, delivered to your door.',
                about_ar='موبايلات ولابتوبات وساعات ذكية، توصل لحد باب بيتك.',
                call_us=sample.call_us if sample else '')
        if not DeliveryFee.objects.exists():
            DeliveryFee.objects.create(fee=40)

        if not options['keep_dummy']:
            # dummy_data.py only uses the photos products/1.jpg to products/15.jpg.
            dummy_photos = [f'products/{n}.jpg' for n in range(1, 16)]
            hidden = Product.objects.filter(is_active=True, name_ar='', image__in=dummy_photos).update(is_active=False)
            Brand.objects.exclude(pk__in=[b.pk for b in brands.values()]).filter(
                name_ar='', image__in=['brand/apple.jpg', *(f'brand/{b[2]}' for b in BRANDS)]).update(is_active=False)
            self.stdout.write(f'Hidden random products: {hidden}')
        self.stdout.write(self.style.SUCCESS('The store is ready.'))
