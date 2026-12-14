from django.core.management.base import BaseCommand

from apps.catalog.models import load_catalog


class Command(BaseCommand):
    help = 'تحميل أو تحديث المحافظات والمدن والتصنيفات والمهارات من apps/catalog/data.py'

    def handle(self, *args, **options):
        load_catalog()
        self.stdout.write(self.style.SUCCESS('تم تحديث البيانات المرجعية.'))
