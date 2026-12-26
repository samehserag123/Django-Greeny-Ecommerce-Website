from django.db import models
from django.utils.translation import gettext_lazy as _

from utils.i18n import localized

from .themes import DEFAULT_THEME, THEMES


class Company(models.Model):
    """Store details shown on every page. The most recently added row is used."""
    name = models.CharField(_('name'), max_length=100)
    name_ar = models.CharField(_('name (Arabic)'), max_length=100, blank=True)
    logo = models.ImageField(_('logo'), upload_to='company', blank=True)
    call_us = models.CharField(_('phone'), max_length=20, blank=True)
    email_us = models.CharField(_('email'), max_length=100, blank=True)
    about = models.TextField(_('about'), max_length=200)
    about_ar = models.TextField(_('about (Arabic)'), max_length=200, blank=True)
    fb_link = models.URLField(null=True, blank=True)
    tw_link = models.URLField(null=True, blank=True)
    insta_link = models.URLField(null=True, blank=True)
    email = models.TextField(max_length=50, blank=True)
    address = models.CharField(_('address'), max_length=200, blank=True)
    address_ar = models.CharField(_('address (Arabic)'), max_length=200, blank=True)
    phones = models.TextField(max_length=50, blank=True)
    theme = models.CharField(_('store look'), max_length=20, choices=THEMES, default=DEFAULT_THEME)
    allow_theme_switch = models.BooleanField(_('visitors can change the look'), default=True)

    class Meta:
        verbose_name = _('store details')
        verbose_name_plural = _('store details')

    def __str__(self):
        return self.name

    @property
    def display_name(self):
        return localized(self, 'name')

    @property
    def display_about(self):
        return localized(self, 'about')

    @property
    def display_address(self):
        return localized(self, 'address')


class DeliveryFee(models.Model):
    fee = models.FloatField()

    def __str__(self):
        return str(self.fee)
