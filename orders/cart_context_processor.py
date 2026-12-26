from django.db.models import Sum

from .models import CartDetail


def cart_summary(request):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'cart_count': 0}
    lines = CartDetail.objects.filter(cart__user=user, cart__status='Inprogress', product__is_active=True)
    return {'cart_count': lines.aggregate(n=Sum('quantity'))['n'] or 0}
