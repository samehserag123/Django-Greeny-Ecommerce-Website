from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.utils.translation import gettext_lazy as _

ROLES = {
    'Cashier': ['use_till'],
    'Store manager': ['use_till', 'manage_sales', 'manage_stock'],
}


def create_roles(sender, using, **kwargs):
    """Two ready groups. They are only filled when created, so later edits in the admin are kept."""
    from django.contrib.auth.models import Group, Permission
    for name, codenames in ROLES.items():
        group, created = Group.objects.using(using).get_or_create(name=name)
        if created:
            group.permissions.set(Permission.objects.using(using).filter(
                content_type__app_label__in=['sales', 'inventory'], codename__in=codenames))


class SalesConfig(AppConfig):
    name = 'sales'
    verbose_name = _('Shop sales')

    def ready(self):
        post_migrate.connect(create_roles, sender=self)
