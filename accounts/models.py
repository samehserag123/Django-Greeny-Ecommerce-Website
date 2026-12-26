from django.db import models
from django.contrib.auth.models import User
from utils.Generate_code import generate_code
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _
# Create your models here.


class Profile(models.Model):
    user = models.OneToOneField(User, related_name='profile', on_delete=models.CASCADE)
    image = models.ImageField(upload_to='profile', null=True, blank=True, default='default.png')
    code = models.CharField(max_length=8,default=generate_code)

@receiver(post_save,sender=User,)
def Create_profile(sender,instance,created,**kwargs):
    if created:
        Profile.objects.create(user = instance)

phone_number = (
    ('Primary', _('Primary')),
    ('Secondary', _('Secondary'))
)

class UserNumbers(models.Model):
    user = models.ForeignKey(User, related_name='user_phones', on_delete=models.CASCADE)
    number = models.CharField(_('number'), max_length=20)
    type = models.CharField(_('type'), max_length=12, choices=phone_number)

address_choices = (
    ('Home', _('Home address')),
    ('Office', _('Office')),
    ('Business', _('Business')),
    ('Academy', _('Academy')),
    ('Other', _('Other'))
)

class UserAddress(models.Model): 
    user = models.ForeignKey(User, related_name='user_address', on_delete=models.CASCADE)
    type = models.CharField(_('type'), max_length=12, choices=address_choices)
    city = models.CharField(_('city'), max_length=60)
    region = models.CharField(_('region'), max_length=60)
    street = models.CharField(_('street'), max_length=120)
    appartment = models.CharField(_('apartment'), max_length=40, blank=True)
    notes = models.CharField(_('notes'), max_length=200, blank=True)

    @property
    def one_line(self):
        return ' - '.join(part for part in [self.street, self.appartment, self.region] if part)
