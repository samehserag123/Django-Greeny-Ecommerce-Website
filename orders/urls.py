from django.urls import path

from . import views
from .api import CartDetailApi, CreateOrder, OrderListApi

app_name = 'orders'

urlpatterns = [
    path('', views.order_list, name='order_list'),
    path('cart', views.cart, name='cart'),
    path('cart/line/<int:pk>', views.update_line, name='update_line'),
    path('cart/coupon', views.apply_coupon, name='apply_coupon'),
    path('add-to-cart', views.add_to_cart, name='add_to_cart'),
    path('checkout', views.checkout, name='checkout'),
    path('done/<str:code>', views.order_success, name='order_success'),
    path('cancel/<str:code>', views.cancel, name='cancel'),
    path('payment/success', views.payment_success, name='payment_success'),
    path('payment/cancel/<str:code>', views.payment_cancel, name='payment_cancel'),
    path('payment/webhook', views.stripe_webhook, name='stripe_webhook'),

    # api
    path('api/<str:username>/orders', OrderListApi.as_view()),
    path('api/<str:username>/orders-complete', CreateOrder.as_view()),
    path('api/<str:username>/carts', CartDetailApi.as_view()),
]
