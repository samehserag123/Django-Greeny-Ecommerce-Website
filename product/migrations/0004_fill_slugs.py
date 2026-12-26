from django.db import migrations
from django.utils.text import slugify


def fill_slugs(apps, schema_editor):
    """Give every product and brand its own slug; pages with a missing or shared slug crashed."""
    for model_name in ['Product', 'Brand']:
        model = apps.get_model('product', model_name)
        used = set()
        for row in model.objects.order_by('id').only('id', 'name', 'slug').iterator():
            base = row.slug or slugify(row.name)[:40].strip('-') or f'{model_name.lower()}-{row.pk}'
            slug, n = base, 2
            while slug in used:
                slug, n = f'{base[:40]}-{n}', n + 1
            used.add(slug)
            if slug != row.slug:
                model.objects.filter(pk=row.pk).update(slug=slug)


class Migration(migrations.Migration):

    dependencies = [('product', '0003_bilingual_store')]

    operations = [migrations.RunPython(fill_slugs, migrations.RunPython.noop)]
