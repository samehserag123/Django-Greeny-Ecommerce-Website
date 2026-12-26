from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.mail import send_mail
from django.db.models import Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.crypto import constant_time_compare
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from orders.models import ORDER_STATUS, Order
from product.models import LOW_STOCK, Brand, Product, ProductReview

from .forms import AddressForm, NameForm, PhoneForm, SignupForm
from .models import UserAddress, UserNumbers
from .tasks import celery_send_emails

PROFILE_FORMS = {'name': NameForm, 'phone': PhoneForm, 'address': AddressForm}


@login_required
def profile(request):
    forms = {
        'name': NameForm(instance=request.user, prefix='name'),
        'phone': PhoneForm(prefix='phone'),
        'address': AddressForm(prefix='address'),
    }
    kind = request.POST.get('form')
    if request.method == 'POST' and kind in PROFILE_FORMS:
        # Validating a model form changes its instance, so don't hand it request.user itself.
        instance = User.objects.get(pk=request.user.pk) if kind == 'name' else None
        form = PROFILE_FORMS[kind](request.POST, instance=instance, prefix=kind)
        if form.is_valid():
            item = form.save(commit=False)
            if kind != 'name':
                item.user = request.user
            item.save()
            messages.success(request, _('Your changes were saved.'))
            return redirect('accounts:profile')
        forms[kind] = form
    return render(request, 'accounts/profile.html', {
        'forms': forms,
        'numbers': request.user.user_phones.all(),
        'addresses': request.user.user_address.all(),
    })


@require_POST
@login_required
def delete_contact(request, kind, pk):
    model = {'phone': UserNumbers, 'address': UserAddress}[kind]
    get_object_or_404(model, pk=pk, user=request.user).delete()
    return redirect('accounts:profile')


def Signup(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = SignupForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        user = form.save(commit=False)
        user.is_active = not settings.REQUIRE_EMAIL_ACTIVATION
        user.save()
        if user.is_active:
            login(request, user)
            messages.success(request, _('Welcome! Your account is ready.'))
            return redirect('home')
        send_mail(
            _('Activate your account'),
            _('Welcome %(username)s,\nuse this code to activate your account: %(code)s')
            % {'username': user.username, 'code': user.profile.code},
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
        )
        return redirect('accounts:user_activate', username=user.username)
    return render(request, 'registration/signup.html', {'form': form})


def user_activate(request, username):
    if request.method == 'POST':
        user = User.objects.filter(username=username, is_active=False).select_related('profile').first()
        code = request.POST.get('code', '').strip()
        # A used code is blanked, so an account disabled later can't be reopened with it.
        if user and code and constant_time_compare(code, user.profile.code.strip()):
            user.profile.code = ''
            user.profile.save()
            user.is_active = True
            user.save()
            messages.success(request, _('Your account is active. You can sign in now.'))
            return redirect('login')
        messages.error(request, _('This code is not correct.'))
    return render(request, 'registration/activate.html')


@staff_member_required(login_url='login')
def dashboard(request):
    per_status = dict(Order.objects.values_list('status').annotate(Count('id')))
    return render(request, 'accounts/dashboard.html', {
        'users': User.objects.count(),
        'products': Product.objects.filter(is_active=True).count(),
        'brands': Brand.objects.filter(is_active=True).count(),
        'reviews': ProductReview.objects.count(),
        'orders': sum(per_status.values()),
        'statuses': [(label, per_status.get(value, 0)) for value, label in ORDER_STATUS],
        'low_stock': Product.objects.filter(is_active=True, stock__lte=LOW_STOCK).order_by('stock', 'name')[:10],
        'recent_orders': Order.objects.select_related('user').prefetch_related('order_detail').order_by('-order_time')[:8],
    })


@staff_member_required(login_url='login')
@require_POST
def send_email(request):
    celery_send_emails.delay(10)
    return JsonResponse({'status': 'queued'})
